"""
Load the DfE January school census, school level, into the lake: pupils by national curriculum year group,
plus headcount, FTE, FSM, first language and ethnicity, for every school in England, January 2012 to date.

Sources (one file set per census year):
    January 2012-2019   gov.uk "Schools, pupils and their characteristics: January <year>" underlying data ZIP.
                        2012-2018: a school-level pupils file and a school-level NC year file;
                        2019: one school-level pupil characteristics file.
    January 2020-       Explore Education Statistics (EES) "Schools, pupils and their characteristics", each
                        release's supporting file "School level underlying data" (one census year per release).
    LA check            The latest EES release's LA-level "number of pupils by national curriculum year group and
                        sex" data set, for the West Berkshire spot check.
January 2010 and 2011 aren't loaded: their school-level files have headcount by age only, no year group.

Tables:
    s3://dantelore.data.incoming/dfe_school_census_files/census_year=<yyyy>/   the source CSVs, byte for byte
    incoming.dfe_school_census_values        every published value, long: one row per school x source column,
                                             as published (strings), partitioned by census_year (January year)
    incoming.dfe_school_census_la_year_groups  LA-level year-group CSV as published, partitioned by release
    lake.dfe_school_census                   one row per school x census year (wide)
    lake.dfe_school_census_year_groups       one row per school x census year x year group

Usage:
    python dfe_school_census/dfe_school_census_load.py                     # every year, then lake + checks
    python dfe_school_census/dfe_school_census_load.py --years 2026        # one census year
    python dfe_school_census/dfe_school_census_load.py --lake-only
"""

import argparse
import csv
import io
import re
import sys
import tempfile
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
FILES_PREFIX = "dfe_school_census_files"
VALUES_TABLE = "dfe_school_census_values"
LA_TABLE = "dfe_school_census_la_year_groups"
LAKE_TABLES = ["dfe_school_census", "dfe_school_census_year_groups"]
SQL_DIR = Path(__file__).parent

CONTENT_API = "https://content.explore-education-statistics.service.gov.uk/api"
PUBLICATION = "school-pupils-and-their-characteristics"
GOVUK_PAGE = "https://www.gov.uk/api/content/government/statistics/schools-pupils-and-their-characteristics-january-{year}"
GOVUK_YEARS = range(2012, 2020)
FIRST_EES_RELEASE = "2019-20"

# Which CSVs in a gov.uk underlying data ZIP are school level, pupils (not classes, cross-border or AP)
GOVUK_FILE_INCLUDE = re.compile(r"(pupil|ncyear)", re.I)
GOVUK_FILE_EXCLUDE = re.compile(r"(cbm|ncyrgrp|apcensus|classes|school_characteristics)", re.I)

LA_COLUMNS = ["time_period", "time_identifier", "geographic_level", "country_code", "country_name", "region_name",
              "region_code", "old_la_code", "la_name", "new_la_code", "phase_type_grouping", "sex", "ncyear",
              "full_time", "part_time", "headcount", "fte"]

# Published markers in numeric columns: '..' not collected for this school type, 'x' 1 or 2 pupils (2012-2014),
# '>' upper suppression (2012-2014), 'z' not applicable, 'c' confidential, '' blank
KNOWN_CODES = {"", "..", "x", ">", "z", "c"}
NUMERIC_KEY = re.compile(r"^(part_time_|full_time_|number_|%_|headcount|fte_|total_|female_boarders|male_boarders)")


def column_key(name):
    """Normalise a published column name so the same field lines up across years. Renames only."""
    k = name.strip().lower()
    k = re.sub(r"\((un)?rounded\)", "", k)
    k = k.replace("girls", "female").replace("boys", "male")
    k = re.sub(r"^girl_", "female_", re.sub(r"^boy_", "male_", re.sub(r"[^a-z0-9%]+", "_", k).strip("_")))
    return k


def decode(raw):
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


# --- finding the files -----------------------------------------------------------------------------------------

def govuk_files(year):
    attachments = requests.get(GOVUK_PAGE.format(year=year), timeout=60).json()["details"]["attachments"]
    zips = [a["url"] for a in attachments
            if a.get("url", "").lower().endswith(".zip")
            and "underlying" in (a.get("title", "") + a["url"]).lower()
            and not re.search(r"annex|xbm", a["url"], re.I)]
    if len(zips) != 1:
        raise Exception(f"January {year}: expected one underlying data ZIP, found {zips}")
    archive = zipfile.ZipFile(io.BytesIO(requests.get(zips[0], timeout=600).content))
    names = [n for n in archive.namelist() if n.lower().endswith(".csv") and GOVUK_FILE_INCLUDE.search(n)
             and not GOVUK_FILE_EXCLUDE.search(n)]
    if not 1 <= len(names) <= 2:
        raise Exception(f"January {year}: expected one or two school-level pupil files, found {names}")
    source = f"gov.uk {zips[0].rsplit('/', 1)[-1]}"
    return [(source, Path(n).name, archive.read(n)) for n in names]


def ees_releases():
    releases = requests.get(f"{CONTENT_API}/publications/{PUBLICATION}/releases", timeout=60).json()
    return sorted(r["slug"] for r in releases if r["slug"] >= FIRST_EES_RELEASE)


def ees_data_content(slug):
    response = requests.get(f"{CONTENT_API}/publications/{PUBLICATION}/releases/{slug}/data-content", timeout=60)
    response.raise_for_status()
    return response.json()


def ees_files(slug):
    content = ees_data_content(slug)
    files = [f for f in content["supportingFiles"]
             if re.search(r"school level underlying data", f["title"], re.I) and "class size" not in f["title"].lower()]
    if len(files) != 1:
        raise Exception(f"EES {slug}: expected one school-level supporting file, found {[f['title'] for f in files]}")
    url = f"{CONTENT_API}/releases/{content['releaseVersionId']}/files/{files[0]['fileId']}"
    response = requests.get(url, timeout=600)
    response.raise_for_status()
    return [(f"EES {slug}", files[0]["filename"], response.content)]


def census_sources():
    """census year (January) -> function returning [(source, file name, bytes)]"""
    sources = {year: (lambda y=year: govuk_files(y)) for year in GOVUK_YEARS}
    for slug in ees_releases():
        sources[int(slug[:4]) + 1] = (lambda s=slug: ees_files(s))
    return sources


# --- incoming --------------------------------------------------------------------------------------------------

VALUES_SCHEMA = pa.schema([("source", pa.string()), ("source_file", pa.string()), ("source_row", pa.int32()),
                           ("urn", pa.string()), ("laestab", pa.string()), ("source_column", pa.string()),
                           ("column_key", pa.string()), ("value", pa.string())])


def to_values(source, name, raw):
    """One row per school x published column. Fails on ragged rows, missing IDs or unknown codes.

    Keeps school rows only: the January 2019 file also carries national, regional and LA totals, and blank rows.
    The 2012 and 2013 pupils files have no LAESTAB column, so it's built from old_la_code + estab (as DfE does).
    """
    rows = list(csv.reader(io.StringIO(decode(raw))))
    header, body = rows[0], [r for r in rows[1:] if any(c.strip() for c in r)]
    keys = [column_key(h) for h in header]
    if len(set(keys)) != len(keys):
        raise Exception(f"{name}: columns collide once normalised: {sorted(k for k in keys if keys.count(k) > 1)}")
    if any(len(r) != len(header) for r in body):
        raise Exception(f"{name}: ragged rows")
    if "geographic_level" in keys:
        level = keys.index("geographic_level")
        skipped = len(body)
        body = [r for r in body if r[level] == "School"]
        print(f"  {name}: skipped {skipped - len(body)} national, regional and LA rows")

    def col(*candidates):
        return next((keys.index(c) for c in candidates if c in keys), None)

    urn_col, laestab_col = col("urn", "school_urn"), col("laestab", "school_laestab")
    la_col, estab_col = col("old_la_code"), col("estab")
    if urn_col is None or (laestab_col is None and (la_col is None or estab_col is None)):
        raise Exception(f"{name}: no URN or LAESTAB column")
    urns = [r[urn_col].strip() for r in body]
    laestabs = [r[laestab_col].strip() if laestab_col is not None else r[la_col].strip() + r[estab_col].strip().zfill(4)
                for r in body]
    if not all(urns) or not all(laestabs) or any(not re.fullmatch(r"\d{7}", x) for x in laestabs):
        raise Exception(f"{name}: a school row has no URN or a malformed LAESTAB")

    n = len(body)
    unknown, tables = {}, []
    ids = {"source_row": pa.array(range(1, n + 1), pa.int32()), "urn": pa.array(urns), "laestab": pa.array(laestabs)}
    for j, (h, k) in enumerate(zip(header, keys)):
        values = [r[j] for r in body]
        if NUMERIC_KEY.match(k):
            for v in values:
                s = v.strip()
                if s not in KNOWN_CODES:
                    try:
                        float(s)
                    except ValueError:
                        unknown.setdefault(k, set()).add(s)
        tables.append(pa.table({
            "source": pa.repeat(pa.scalar(source), n), "source_file": pa.repeat(pa.scalar(name), n),
            **ids,
            "source_column": pa.repeat(pa.scalar(h.strip()), n), "column_key": pa.repeat(pa.scalar(k), n),
            "value": pa.array(values, pa.string()),
        }, schema=VALUES_SCHEMA))
    if unknown:
        raise Exception(f"{name}: unknown codes in numeric columns: { {k: sorted(v)[:5] for k, v in unknown.items()} }")
    print(f"  {name}: {n:,} schools, {len(header)} columns")
    return pa.concat_tables(tables)


def load_census_year(year, fetch):
    print(f"January {year}")
    files = fetch()
    tables = [to_values(source, name, raw) for source, name, raw in files]

    files_prefix = f"{FILES_PREFIX}/census_year={year}/"
    values_prefix = f"{VALUES_TABLE}/census_year={year}/"
    delete_folder_from_s3(S3_INCOMING_BUCKET, files_prefix)
    delete_folder_from_s3(S3_INCOMING_BUCKET, values_prefix)
    with tempfile.TemporaryDirectory() as tmp:
        for _, name, raw in files:
            path = Path(tmp) / name
            path.write_bytes(raw)
            load_file_to_s3(str(path), S3_INCOMING_BUCKET, files_prefix + name)
        path = Path(tmp) / f"{VALUES_TABLE}_{year}.parquet"
        # School by school (as published) compresses ~5x better than column by column
        values = pa.concat_tables(tables).sort_by([("source_file", "ascending"), ("source_row", "ascending")])
        pq.write_table(values, path, compression="snappy")
        load_file_to_s3(str(path), S3_INCOMING_BUCKET, values_prefix + path.name)
    add_glue_partition("census_year", str(year), VALUES_TABLE, "incoming", ATHENA_RESULTS_BUCKET)


def load_la_year_groups():
    """The latest EES release's LA-level year group data set, as published."""
    slug = ees_releases()[-1]
    content = ees_data_content(slug)
    data_sets = [d for d in content["dataSets"]
                 if re.search(r"national curriculum year group and sex", d.get("title", ""), re.I)]
    if len(data_sets) != 1:
        raise Exception(f"EES {slug}: expected one year group and sex data set, found {[d['title'] for d in data_sets]}")
    response = requests.get(f"{CONTENT_API}/releases/{content['releaseVersionId']}/files",
                            params={"fileIds": data_sets[0]["fileId"]}, timeout=600)
    response.raise_for_status()
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    names = [n for n in archive.namelist() if n.startswith("data/") and n.endswith(".csv")]
    if len(names) != 1:
        raise Exception(f"EES {slug}: expected one CSV in the data set ZIP, found {names}")
    raw = archive.read(names[0])
    header = next(csv.reader(io.StringIO(decode(raw[:10000]))))
    if header != LA_COLUMNS:
        raise Exception(f"{names[0]}: columns changed.\n  expected {LA_COLUMNS}\n  got      {header}")
    prefix = f"{LA_TABLE}/release={slug}/"
    delete_folder_from_s3(S3_INCOMING_BUCKET, prefix)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / Path(names[0]).name
        path.write_bytes(raw)
        load_file_to_s3(str(path), S3_INCOMING_BUCKET, prefix + path.name)
    add_glue_partition("release", slug, LA_TABLE, "incoming", ATHENA_RESULTS_BUCKET)


# --- lake and checks -------------------------------------------------------------------------------------------

def build_lake():
    for table in LAKE_TABLES:
        print(f"Building lake.{table}")
        delete_folder_from_s3(S3_LAKE_BUCKET, f"{table}/")
        run_athena_statement((SQL_DIR / f"lake_{table}.sql").read_text(), "lake", ATHENA_RESULTS_BUCKET,
                             wait_seconds=600)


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

    counts = q("""
        select w.census_year, w.schools, w.state_funded_schools, i.schools_incoming, y.schools_with_year_groups,
               w.headcount_of_pupils
        from (select census_january_year as census_year, count(*) as schools, count_if(is_state_funded) as state_funded_schools,
                     sum(headcount_of_pupils) as headcount_of_pupils
              from lake.dfe_school_census group by 1) w
        left join (select cast(census_year as integer) as census_year, count(distinct (urn, laestab)) as schools_incoming
                   from incoming.dfe_school_census_values group by 1) i on w.census_year = i.census_year
        left join (select census_january_year as census_year, count(distinct (urn, laestab)) as schools_with_year_groups
                   from lake.dfe_school_census_year_groups group by 1) y on w.census_year = y.census_year
        order by 1""")
    print_rows("Schools per census year (January)", counts)
    if any(r["schools"] != r["schools_incoming"] for r in counts):
        failures.append("lake school counts differ from incoming")

    dupes = q("""select count(*) as n from (select census_january_year, laestab from lake.dfe_school_census
                 group by 1, 2 having count(*) > 1)""")[0]["n"]
    print(f"\nDuplicate LAESTAB x census year: {dupes}")
    if dupes != "0":
        failures.append("duplicate LAESTAB x census year")

    # 2012-2018 publish headcount, FTE and sex totals in both the pupils and NC year files; they should agree
    print_rows("Fields published twice for a school with different values (2012-2018 files overlap)", q("""
        select census_year, column_key, count(*) as schools
        from (select census_year, laestab, column_key from incoming.dfe_school_census_values
              group by 1, 2, 3 having count(distinct trim(value)) > 1)
        group by 1, 2 order by 1, 2"""))

    missing = q("""select count_if(headcount_of_pupils is null) as no_headcount,
                          count_if(old_la_code is null) as no_la, count_if(phase_type_grouping is null) as no_phase_type
                   from lake.dfe_school_census""")
    print_rows("Missing key fields", missing)

    print_rows("Year-group headcounts vs school headcount, state-funded schools (reported, not fixed)", q("""
        select census_january_year as census_year, count(*) as schools,
               count_if(year_group_headcount_sum = headcount_of_pupils) as sum_matches,
               count_if(year_group_headcount_sum <> headcount_of_pupils) as sum_differs,
               count_if(year_group_headcount_sum is null) as year_groups_suppressed,
               sum(headcount_of_pupils - year_group_headcount_sum) as total_difference
        from lake.dfe_school_census where is_state_funded group by 1 order by 1"""))

    print_rows("Codes in place of numbers (null value, code kept in suppression_codes), by census year", q("""
        select census_january_year as census_year, v as code, count(*) as n_values
        from lake.dfe_school_census cross join unnest(suppression_codes) as t(k, v)
        group by 1, 2 order by 1, 2"""))
    print_rows("Year-group rows with a suppressed component", q("""
        select census_january_year as census_year, count(*) as rows, count_if(headcount is null) as headcount_null
        from lake.dfe_school_census_year_groups group by 1 having count_if(headcount is null) > 0 order by 1"""))

    # West Berkshire: school-level year groups summed against the LA-level data set, state-funded primary and
    # secondary, every year the LA file covers
    wb = q("""
        with school as (
            select y.census_january_year as census_year, w.phase_type_grouping, y.year_group, sum(y.headcount) as school_headcount,
                   count_if(y.headcount is null) as suppressed
            from lake.dfe_school_census_year_groups y
            join lake.dfe_school_census w on w.census_january_year = y.census_january_year and w.laestab = y.laestab
            where w.old_la_code = '869'
              and w.phase_type_grouping in ('State-funded primary', 'State-funded secondary')
            group by 1, 2, 3
        ),
        la as (
            select cast(substr(time_period, 1, 4) as integer) + 1 as census_year, phase_type_grouping,
                   case ncyear when 'Reception' then 'R' when 'Not followed' then 'X'
                        when 'Early 1' then 'E1' when 'Early 2' then 'E2'
                        when 'Nursery 1' then 'N1' when 'Nursery 2' then 'N2'
                        else regexp_replace(ncyear, '^Year ', '') end as year_group,
                   try_cast(headcount as integer) as la_headcount
            from incoming.dfe_school_census_la_year_groups
            where release = (select max(release) from incoming.dfe_school_census_la_year_groups)
              and geographic_level = 'Local authority' and old_la_code = '869' and sex = 'Total'
        )
        select s.phase_type_grouping as phase, s.census_year,
               sum(s.school_headcount) as school_level, sum(l.la_headcount) as la_level,
               sum(s.school_headcount) - sum(l.la_headcount) as difference,
               sum(case when s.year_group = 'R' then s.school_headcount end) as school_reception,
               sum(case when s.year_group = 'R' then l.la_headcount end) as la_reception,
               sum(s.suppressed) as suppressed_cells
        from school s join la l
          on s.census_year = l.census_year and s.phase_type_grouping = l.phase_type_grouping
         and s.year_group = l.year_group
        group by 1, 2 order by 1, 2""")
    print_rows("West Berkshire (869): school-level year groups vs LA-level data set (state-funded)", wb)
    if not wb:
        print("  WARNING: no rows matched the LA-level data set")
    elif any(r["difference"] != "0" for r in wb):
        print("  WARNING: West Berkshire school-level totals differ from the LA-level data set")

    if failures:
        raise Exception(f"Quality checks failed: {failures}")
    print("\nHard checks passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--years", type=int, nargs="*", help="Census years (January) to load; default all")
    parser.add_argument("--lake-only", action="store_true", help="Rebuild the lake tables and run checks only")
    args = parser.parse_args()

    if not args.lake_only:
        sources = census_sources()
        for year in sorted(args.years or sources):
            load_census_year(year, sources[year])
        load_la_year_groups()
    build_lake()
    quality_checks()


if __name__ == "__main__":
    main()
