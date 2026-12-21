"""
Load DfE key stage 2 attainment by school into the lake: for each state-funded primary school in England, each
year's KS2 results as published in the school performance data: eligible pupils, % meeting the expected standard and
the higher standard in reading, writing and maths (RWM) combined, subject results and average scaled scores,
KS1-KS2 progress scores where published, and results for disadvantaged and other pupils.

Source: Explore Education Statistics, "Key stage 2 attainment"
    https://explore-education-statistics.service.gov.uk/find-statistics/key-stage-2-attainment
    Each release with school-level ("institution level") data sets, read through the EES content API:
        2023-24          "Key stage 2 institution level 2024 final data - Schools (performance)" and
                         "... - Schools (School information)": 2024 results, and 2023 for comparison
        2024-25-revised  "Key stage 2 institution level - Schools (performance)" and "(School information)":
                         2025 results, and 2023 and 2024 for comparison
        2025-26-revised  "... - Schools (performance)" and "... - Schools (information)" (renamed columns): 2026
                         results, and 2024 and 2025 for comparison
    A new revised release (each December) is picked up when the loader reruns, unless its titles or columns change.

    Not available: school-level results for 2016-2019 and 2010-2015 were published only through the "Compare
    school and college performance" download service, which has been retired (its download page now redirects to
    gov.uk "Find and compare schools", and it refuses automated requests); they are not on EES. 2020 and 2021 had no
    KS2 assessments (COVID), and 2022 school-level results were not published. So the lake covers 2023 (from the
    comparison columns of later releases, for schools still open), 2024, 2025 and 2026.

Tables:
    s3://dantelore.data.incoming/dfe_ks2_schools_files/release=<release>/<file>   the EES data set ZIPs, byte for byte
    incoming.dfe_ks2_schools_values   long: one row per published value (school x year x breakdown x subject x
                                      measure); 'z' (not applicable) values are left out; partitioned by release
    lake.dfe_ks2_schools              one row per school x KS2 year (lake_dfe_ks2_schools.sql)

Usage:
    python dfe_ks2_schools/dfe_ks2_schools_load.py
    python dfe_ks2_schools/dfe_ks2_schools_load.py --lake-only
    python dfe_ks2_schools/dfe_ks2_schools_load.py --checks-only
"""
import argparse
import csv
import io
import re
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from helpers.aws import (load_file_to_s3, add_glue_partition, delete_folder_from_s3, run_athena_statement,
                         query_athena)

S3_INCOMING_BUCKET = "dantelore.data.incoming"
S3_LAKE_BUCKET = "dantelore.data.lake"
ATHENA_RESULTS_BUCKET = "dantelore.queryresults"
TABLE = "dfe_ks2_schools_values"
FILES_PREFIX = "dfe_ks2_schools_files"
CONTENT_API = "https://content.explore-education-statistics.service.gov.uk/api"
PUBLICATION = "key-stage-2-attainment"
USER_AGENT = {"User-Agent": "gov-etl data loader"}
SQL_DIR = Path(__file__).parent
DATASET = re.compile(r"institution(al)? level.*-\s*Schools \((performance|(?:School )?information)\)", re.I)
KEYS = ["time_period", "school_urn", "school_laestab", "school_name"]
PERFORMANCE_KEYS = ["breakdown_topic", "breakdown", "subject"]
SKIP = {"time_identifier", "geographic_level", "country_code", "country_name", "version"}
PERFORMANCE_SKIP = {"old_la_code", "new_la_code", "la_name"}  # in the performance file from 2026; also in the information file
BATCH = 500_000

SCHEMA = pa.schema([("source_file", pa.string()), ("source_row", pa.int32()), ("time_period", pa.string()),
                    ("urn", pa.string()), ("laestab", pa.string()), ("school_name", pa.string()),
                    ("breakdown_topic", pa.string()), ("breakdown", pa.string()), ("subject", pa.string()),
                    ("field", pa.string()), ("value", pa.string())])


def get(url, **kwargs):
    for attempt in range(6):
        r = requests.get(url, headers=USER_AGENT, timeout=900, **kwargs)
        if r.status_code not in (429, 500, 502, 503, 504):
            r.raise_for_status()
            return r
        time.sleep(10 * (attempt + 1))
    r.raise_for_status()


def kind_of(dataset):
    """"performance" or "school information" (titled "(School information)" to 2025, "(information)" in 2026)."""
    return "performance" if DATASET.search(dataset["title"])[2].lower() == "performance" else "school information"


def releases():
    """[(slug, releaseVersionId, [data set dicts])] for releases with school-level data sets."""
    out = []
    for item in get(f"{CONTENT_API}/publications/{PUBLICATION}/releases").json():
        slug = item["slug"]
        content = get(f"{CONTENT_API}/publications/{PUBLICATION}/releases/{slug}/data-content").json()
        sets = [d for d in content["dataSets"] if DATASET.search(d["title"])]
        if not sets:
            continue
        kinds = sorted(kind_of(d) for d in sets)
        if kinds != ["performance", "school information"]:
            raise ValueError(f"{slug}: expected one performance and one school information data set, got "
                             f"{[d['title'] for d in sets]}")
        out.append((slug, content["releaseVersionId"], sets))
    return sorted(out)


def columns_rows(raw):
    text = raw.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text))
    header = next(reader)
    if len(set(header)) != len(header):
        raise ValueError(f"repeated column names: {header}")
    return header, reader


def parse(name, raw, kind, writer):
    """Write one CSV's values, long, to the parquet writer. Returns (rows, values, schools per year)."""
    header, reader = columns_rows(raw)
    keys = KEYS + (PERFORMANCE_KEYS if kind == "performance" else [])
    missing = [k for k in keys if k not in header]
    if missing:
        raise ValueError(f"{name}: missing columns {missing}")
    idx = {c: i for i, c in enumerate(header)}
    skip = SKIP | (PERFORMANCE_SKIP if kind == "performance" else set())
    measures = [c for c in header if c not in keys and c not in skip]
    batch = {f.name: [] for f in SCHEMA}
    seen, years = set(), {}
    rows = values = 0

    def flush():
        writer.write_table(pa.table(batch, schema=SCHEMA))
        for v in batch.values():
            v.clear()

    for n, r in enumerate(reader, start=2):
        if len(r) != len(header):
            raise ValueError(f"{name} row {n}: {len(r)} cells for {len(header)} columns")
        k = tuple(r[idx[c]] for c in keys)
        urn = r[idx["school_urn"]]
        if not re.fullmatch(r"\d{6}", urn) or not re.fullmatch(r"\d{7}", r[idx["school_laestab"]]):
            raise ValueError(f"{name} row {n}: URN {urn!r} / LAESTAB {r[idx['school_laestab']]!r}")
        if not re.fullmatch(r"\d{6}", r[idx["time_period"]]):
            raise ValueError(f"{name} row {n}: time period {r[idx['time_period']]!r}")
        if k in seen:
            raise ValueError(f"{name} row {n}: repeated {k}")
        seen.add(k)
        years.setdefault(r[idx["time_period"]], set()).add(urn)
        rows += 1
        topic, breakdown, subject = ((r[idx[c]] for c in PERFORMANCE_KEYS) if kind == "performance"
                                     else ("School information", "", ""))
        for m in measures:
            v = r[idx[m]].strip()
            if v in ("z", ""):
                continue
            for col, x in zip(batch, [name, n, r[idx["time_period"]], urn, r[idx["school_laestab"]],
                                      r[idx["school_name"]], topic, breakdown, subject, m, v]):
                batch[col].append(x)
            values += 1
        if len(batch["urn"]) >= BATCH:
            flush()
    if batch["urn"]:
        flush()
    return rows, values, {y: len(u) for y, u in sorted(years.items())}


def load():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for slug, rv, sets in releases():
            release = slug
            files_prefix = f"{FILES_PREFIX}/release={release}/"
            prefix = f"{TABLE}/release={release}/"
            delete_folder_from_s3(S3_INCOMING_BUCKET, files_prefix)
            delete_folder_from_s3(S3_INCOMING_BUCKET, prefix)
            out = tmp / f"{TABLE}_{release}.parquet"
            with pq.ParquetWriter(out, SCHEMA, compression="snappy") as writer:
                for d in sets:
                    kind = kind_of(d)
                    raw = get(f"{CONTENT_API}/releases/{rv}/files", params={"fileIds": d["fileId"]}).content
                    zname = f"{kind.replace(' ', '_')}_{d['fileId']}.zip"
                    (tmp / zname).write_bytes(raw)
                    load_file_to_s3(str(tmp / zname), S3_INCOMING_BUCKET, files_prefix + zname)
                    z = zipfile.ZipFile(io.BytesIO(raw))
                    csvs = [n for n in z.namelist() if n.startswith("data/") and n.endswith(".csv")]
                    if len(csvs) != 1:
                        raise ValueError(f"{slug} {d['title']}: {z.namelist()}")
                    name = csvs[0].rsplit("/", 1)[-1]
                    rows, values, years = parse(name, z.read(csvs[0]), kind, writer)
                    print(f"  {release}: {name} ({kind}), {rows:,} rows, {values:,} values, schools by year {years}")
            load_file_to_s3(str(out), S3_INCOMING_BUCKET, prefix + out.name)
            add_glue_partition("release", release, TABLE, "incoming", ATHENA_RESULTS_BUCKET)
            for p in tmp.iterdir():
                p.unlink()


# --- lake and checks ----------------------------------------------------------------------------------------------

def build_lake():
    print("Building lake.dfe_ks2_schools")
    delete_folder_from_s3(S3_LAKE_BUCKET, "dfe_ks2_schools/")
    run_athena_statement((SQL_DIR / "lake_dfe_ks2_schools.sql").read_text(), "lake", ATHENA_RESULTS_BUCKET,
                         wait_seconds=900)


def q(sql):
    return query_athena(sql, "lake", ATHENA_RESULTS_BUCKET, wait_seconds=300)


def print_rows(title, rows):
    print(f"\n{title}")
    if not rows:
        print("  (none)")
        return
    cols = list(rows[0])
    widths = [max(len(c), *(len(str(r[c])) for r in rows)) for c in cols]
    print("  " + "  ".join(c.rjust(w) for c, w in zip(cols, widths)))
    for r in rows:
        print("  " + "  ".join(str(r[c]).rjust(w) for c, w in zip(cols, widths)))


def quality_checks():
    failures = []
    per_year = q("""
        select ks2_year, data_basis, count(*) as schools, sum(eligible_pupils) as eligible_pupils,
               count(rwm_expected_pct) as with_rwm, round(avg(rwm_expected_pct), 1) as avg_rwm_expected,
               round(avg(rwm_higher_pct), 1) as avg_rwm_higher, count(reading_progress) as with_progress,
               count(disadvantaged_rwm_expected_pct) as with_disadvantaged, max(release) as release
        from lake.dfe_ks2_schools group by 1, 2 order by 1, 2""")
    print_rows("Schools per KS2 year", per_year)
    inc = q(f"""select cast(substr(time_period, 1, 4) as integer) + 1 as ks2_year, count(distinct urn) as urns
                from incoming.{TABLE} where breakdown_topic <> 'School information' group by 1 order by 1""")
    print_rows("Schools per KS2 year in incoming (any release) vs lake", inc)
    print_rows("Comparison rows dropped: the school-year is there under the converter's other URN", q(f"""
        select cast(substr(time_period, 1, 4) as integer) + 1 as ks2_year, count(distinct v.urn) as urns
        from incoming.{TABLE} v left join lake.dfe_ks2_schools k
          on k.urn = v.urn and k.ks2_year = cast(substr(v.time_period, 1, 4) as integer) + 1
        where v.breakdown_topic <> 'School information' and k.urn is null group by 1 order by 1"""))
    twice = q("""select ks2_year, count(*) as lineages from (select ks2_year, lineage_id from lake.dfe_ks2_schools
                   where lineage_id is not null group by 1, 2 having count(*) > 1) group by 1 order by 1""")
    print_rows("Lineages with more than one URN in a year (e.g. a merger, or a converter not linked by urn_ac)", twice)
    empty = [r["ks2_year"] for r in per_year if r["data_basis"] == "own_year_release" and not r["eligible_pupils"]]
    if empty:
        failures.append(f"no eligible pupils for {empty}: have the information file's columns been renamed?")
    dupes = q("select count(*) as n from (select ks2_year, urn from lake.dfe_ks2_schools group by 1, 2 having count(*) > 1)")
    print_rows("Duplicate (KS2 year, URN)", dupes)
    if dupes[0]["n"] != "0":
        failures.append("duplicate KS2 year x URN")
    bad = q("""select count(*) as n from lake.dfe_ks2_schools
               where rwm_expected_pct not between 0 and 100 or rwm_higher_pct > rwm_expected_pct""")
    print_rows("RWM % outside 0-100, or higher standard above expected", bad)
    if bad[0]["n"] != "0":
        failures.append("RWM percentages out of range")
    coded = q("""select count(*) as n from lake.dfe_ks2_schools cross join unnest(suppression_codes) as t(k, v)
                 where (k = 'rwm_expected_pct' and rwm_expected_pct is not null)
                    or (k = 'eligible_pupils' and eligible_pupils is not null)
                    or (k = 'reading_progress' and reading_progress is not null)""")
    if coded[0]["n"] != "0":
        failures.append("a suppressed value has a number")
    print_rows("Codes in the named fields (null in the lake, code in suppression_codes)", q("""
        select ks2_year, k as field, v as code, count(*) as schools
        from lake.dfe_ks2_schools cross join unnest(suppression_codes) as t(k, v)
        where k in ('rwm_expected_pct', 'rwm_higher_pct', 'eligible_pupils', 'reading_progress',
                    'disadvantaged_rwm_expected_pct')
        group by 1, 2, 3 order by 1, 2, 3"""))
    print_rows("Same school and year in two releases: RWM expected % differs", q("""
        with v as (
            select cast(substr(time_period, 1, 4) as integer) + 1 as ks2_year, urn, release, value
            from incoming.dfe_ks2_schools_values
            where breakdown_topic = 'All pupils' and subject = 'Reading, writing and maths'
              and field = 'expected_standard_pupil_percent'
        )
        select a.ks2_year, a.release as release_a, b.release as release_b, count(*) as schools,
               count_if(a.value <> b.value) as differ
        from v a join v b on a.ks2_year = b.ks2_year and a.urn = b.urn and a.release < b.release
        group by 1, 2, 3 order by 1, 2, 3"""))
    print_rows("URNs not in lake.gias_establishments", q("""
        select ks2_year, count(*) as urns, count_if(g.urn is null) as not_found,
               array_join(slice(array_agg(case when g.urn is null then k.urn end), 1, 10), ', ') as examples
        from lake.dfe_ks2_schools k left join lake.gias_establishments g on g.urn = k.urn group by 1 order by 1"""))
    print_rows("West Berkshire (869)", q("""
        select ks2_year, count(*) as schools, sum(eligible_pupils) as eligible_pupils,
               round(avg(rwm_expected_pct), 1) as avg_rwm_expected, round(avg(rwm_higher_pct), 1) as avg_rwm_higher
        from lake.dfe_ks2_schools where laestab like '869%' group by 1 order by 1"""))
    print_rows("Thatcham primary schools", q("""
        select k.ks2_year, k.urn, k.school_name, k.eligible_pupils, k.rwm_expected_pct, k.rwm_higher_pct,
               k.reading_progress, k.disadvantaged_rwm_expected_pct
        from lake.dfe_ks2_schools k join lake.gias_establishments e on e.urn = k.urn
        where e.la_code = '869' and e.town = 'Thatcham' order by 3, 1"""))
    if failures:
        raise Exception(f"Quality checks failed: {failures}")
    print("\nHard checks passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lake-only", action="store_true", help="Rebuild the lake table and run checks only")
    parser.add_argument("--checks-only", action="store_true", help="Run the quality checks only")
    args = parser.parse_args()
    if not args.lake_only and not args.checks_only:
        load()
    if not args.checks_only:
        build_lake()
    quality_checks()


if __name__ == "__main__":
    main()
