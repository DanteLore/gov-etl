"""
Load ONS mid-year population estimates by single year of age and sex for small areas (LSOA, MSOA) and local
authorities, England and Wales, mid-2011 to date, on 2021 boundaries, into the lake.

Sources:
    LSOA, MSOA   ONS "Lower layer Super Output Area population estimates (supporting information)" and
                 "Middle layer Super Output Area population estimates (supporting information)": the single year
                 of age workbooks (sapelsoasyoa*.xlsx, sapemsoasyoa*.xlsx). Every edition used is on 2021 LSOA/MSOA
                 boundaries: the back series mid-2011 to mid-2022 (published 25 November 2024) and the latest
                 edition (mid-2022 to mid-2025, published 1 December 2026, which revises mid-2022 to mid-2024).
    LA           Nomis NM_2002_1 "Population estimates - local authority based by single year of age", local
                 authority districts as of April 2023, mid-2011 to the latest year (the published ONS mid-year
                 estimates, which the small-area estimates are constrained to).

Tables:
    s3://dantelore.data.incoming/ons_population_estimates_files/edition=<edition>/   source files, byte for byte
    incoming.ons_population_estimates_syoa   one row per area and mid-year as published (total, f0..f90,
                                             m0..m90), partitioned by edition
    lake.ons_population_estimates_syoa       one row per area x mid-year x sex x single year of age, each
                                             mid-year from the latest edition that has it

Usage:
    python ons_population_estimates/ons_population_estimates_load.py                  # every edition, lake, checks
    python ons_population_estimates/ons_population_estimates_load.py --lake-only
"""

import argparse
import csv
import re
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import requests
from python_calamine import CalamineWorkbook

sys.path.insert(0, str(Path(__file__).parent.parent))

from helpers.aws import (load_file_to_s3, add_glue_partition, delete_folder_from_s3, run_athena_statement,
                         query_athena)

S3_INCOMING_BUCKET = "dantelore.data.incoming"
S3_LAKE_BUCKET = "dantelore.data.lake"
ATHENA_RESULTS_BUCKET = "dantelore.queryresults"
FILES_PREFIX = "ons_population_estimates_files"
TABLE = "ons_population_estimates_syoa"
LAKE_TABLE = "ons_population_estimates_syoa"
SQL_DIR = Path(__file__).parent

ONS = "https://www.ons.gov.uk"
DATASETS = "/peoplepopulationandcommunity/populationandmigration/populationestimates/datasets"
# area_type -> ONS dataset (supporting information: single year of age)
ONS_DATASETS = {"lsoa": "lowersuperoutputareamidyearpopulationestimates",
                "msoa": "middlesuperoutputareamidyearpopulationestimates"}
# The back series on 2021 boundaries; the latest edition is found from the dataset page each run.
BACK_SERIES = {"lsoa": ["mid2011tomid2014", "mid2015tomid2018", "mid2019tomid2022"],
               "msoa": ["mid2011tomid2022"]}
NOMIS_URL = "https://www.nomisweb.co.uk/api/v01/dataset/NM_2002_1.bulk.csv"
NOMIS_PARAMS = {"geography": "TYPE424", "time": "2011-latest", "gender": "0,1,2", "c_age": "101...191,200",
                "measures": "20100"}
USER_AGENT = {"User-Agent": "gov-etl data loader"}

AGES = range(91)  # 90 = 90 and over
COUNT_COLUMNS = ["total"] + [f"f{a}" for a in AGES] + [f"m{a}" for a in AGES]
SCHEMA = pa.schema([("source", pa.string()), ("source_file", pa.string()), ("sheet", pa.string()),
                    ("source_row", pa.int32()), ("published", pa.string()), ("mid_year", pa.int32()),
                    ("area_type", pa.string()), ("area_code", pa.string()), ("area_name", pa.string()),
                    ("lad_code", pa.string()), ("lad_vintage", pa.string()), ("lad_2023_code", pa.string()),
                    ("lad_name", pa.string())] + [(c, pa.int32()) for c in COUNT_COLUMNS])
AREA_CODE = {"lsoa": re.compile(r"^[EW]01\d{6}$"), "msoa": re.compile(r"^[EW]02\d{6}$"),
             "lad": re.compile(r"^[EWSN]\d{8}$")}


def get(url, **kwargs):
    """GET with retries: the ONS site rate-limits (429)."""
    for attempt in range(6):
        r = requests.get(url, headers=USER_AGENT, timeout=600, **kwargs)
        if r.status_code not in (429, 500, 502, 503, 504):
            r.raise_for_status()
            return r
        time.sleep(10 * (attempt + 1))
    r.raise_for_status()


def ons_edition(area_type, edition):
    """(file URL, published date) for one edition of a dataset."""
    d = get(f"{ONS}{DATASETS}/{ONS_DATASETS[area_type]}/{edition}/data").json()
    files = [f["file"] for f in d["downloads"] if re.match(rf"sape{area_type[0]}soasyoa\d+\.xlsx$", f["file"])]
    if len(files) != 1:
        raise ValueError(f"{area_type} {edition}: expected one single-year-of-age xlsx, got {d['downloads']}")
    uri = f"{DATASETS}/{ONS_DATASETS[area_type]}/{edition}/{files[0]}"
    return f"{ONS}/file?uri={uri}", d["description"]["releaseDate"][:10]


def editions():
    """[(area_type, edition)] to load: the back series plus the latest edition, if it is on 2021 boundaries."""
    out = []
    for area_type, dataset in ONS_DATASETS.items():
        latest = get(f"{ONS}{DATASETS}/{dataset}/data").json()["datasets"][0]["uri"].rsplit("/", 1)[1]
        out += [(area_type, e) for e in dict.fromkeys(BACK_SERIES[area_type] + [latest])]
    return out


def header_key(h):
    """Map a published column header to our column name."""
    h = h.strip()
    if m := re.fullmatch(r"LAD (\d{4}) Code", h):
        return "lad_2023_code" if m[1] == "2023" else "lad_code"
    if re.fullmatch(r"LAD( \d{4})? Name", h):
        return "lad_name"
    if re.fullmatch(r"[LM]SOA 2021 Code", h):
        return "area_code"
    if re.fullmatch(r"[LM]SOA 2021 Name", h):
        return "area_name"
    if h == "Total":
        return "total"
    if m := re.fullmatch(r"([FM])(\d+)( and over)?", h):
        return f"{m[1].lower()}{m[2]}"
    raise ValueError(f"Unexpected column {h!r}")


def count(value, where):
    """A published count: must be a non-negative whole number (no codes, no blanks)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0 or value != int(value):
        raise ValueError(f"{where}: not a count: {value!r}")
    return int(value)


def parse_ons(path, area_type, edition, published):
    """Every single-year-of-age sheet of an ONS workbook -> one pyarrow table, checking as we go."""
    wb = CalamineWorkbook.from_path(str(path))
    tables = []
    for sheet in wb.sheet_names:
        m = re.fullmatch(rf"Mid-(\d{{4}}) {area_type.upper()} 2021", sheet)
        if not m:
            continue
        rows = wb.get_sheet_by_name(sheet).to_python()
        h = next(i for i, r in enumerate(rows) if "Total" in r)
        header = rows[h]
        keys = [header_key(c) for c in header if str(c).strip()]
        if sorted(k for k in keys if k in COUNT_COLUMNS) != sorted(COUNT_COLUMNS):
            raise ValueError(f"{path.name} {sheet}: missing count columns")
        # The first column is the LAD code the edition is published on (2021 in the back series, 2025 latest)
        lad_vintage = re.fullmatch(r"LAD (\d{4}) Code", str(header[0]).strip())[1]
        data = [r for r in rows[h + 1:] if any(str(c).strip() for c in r)]
        cols = {k: [] for k in keys}
        for n, r in enumerate(data, 1):
            if len(r) < len(keys) or any(str(c).strip() for c in r[len(keys):]):
                raise ValueError(f"{path.name} {sheet} row {n}: ragged row")
            for k, v in zip(keys, r):
                cols[k].append(count(v, f"{path.name} {sheet} row {n} {k}") if k in COUNT_COLUMNS else str(v).strip())
        for n, code in enumerate(cols["area_code"], 1):
            if not AREA_CODE[area_type].match(code):
                raise ValueError(f"{path.name} {sheet} row {n}: bad area code {code!r}")
        bad = [n for n in range(len(data))
               if cols["total"][n] != sum(cols[c][n] for c in COUNT_COLUMNS[1:])]
        if bad:
            raise ValueError(f"{path.name} {sheet}: {len(bad)} rows where the ages don't sum to Total")
        if len(set(cols["area_code"])) != len(data):
            raise ValueError(f"{path.name} {sheet}: duplicate area codes")
        n = len(data)
        tables.append(pa.table({
            "source": pa.repeat(f"ONS {ONS_DATASETS[area_type]} {edition}", n),
            "source_file": pa.repeat(path.name, n), "sheet": pa.repeat(sheet, n),
            "source_row": pa.array(range(1, n + 1), pa.int32()), "published": pa.repeat(published, n),
            "mid_year": pa.repeat(int(m[1]), n).cast(pa.int32()), "area_type": pa.repeat(area_type, n),
            "area_code": cols["area_code"], "area_name": cols["area_name"], "lad_code": cols["lad_code"],
            "lad_vintage": pa.repeat(lad_vintage, n),
            "lad_2023_code": cols.get("lad_2023_code", pa.nulls(n, pa.string())), "lad_name": cols["lad_name"],
            **{c: pa.array(cols[c], pa.int32()) for c in COUNT_COLUMNS}}, schema=SCHEMA))
        print(f"  {sheet}: {n} areas, {sum(cols['total']):,} people")
    if not tables:
        raise ValueError(f"{path.name}: no single-year-of-age sheets")
    return pa.concat_tables(tables)


def nomis_column(header):
    """Nomis bulk header 'Gender: Male; Age: Age 4; measures: Value' -> m4; Total/All Ages -> total."""
    m = re.fullmatch(r"Gender: (Total|Male|Female); Age: (Age (\d+)|Aged (90)\+|All Ages); measures: Value", header)
    if not m:
        raise ValueError(f"Unexpected Nomis column {header!r}")
    if m[2] == "All Ages":
        return "total" if m[1] == "Total" else None
    return None if m[1] == "Total" else f"{m[1][0].lower()}{m[3] or m[4]}"


def parse_nomis(path, published):
    with open(path, newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        if header[:3] != ["date", "geography", "geography code"]:
            raise ValueError(f"Unexpected Nomis header {header[:3]}")
        keys = [nomis_column(h) for h in header[3:]]
        if sorted(k for k in keys if k) != sorted(COUNT_COLUMNS):
            raise ValueError("Nomis file is missing ages")
        rows = list(reader)
    cols = {c: [] for c in COUNT_COLUMNS}
    for n, r in enumerate(rows, 1):
        if not AREA_CODE["lad"].match(r[2]):
            raise ValueError(f"Nomis row {n}: bad LA code {r[2]!r}")
        for k, v in zip(keys, r[3:]):
            if k:
                cols[k].append(count(float(v), f"Nomis row {n} {k}"))
    bad = [n for n in range(len(rows)) if cols["total"][n] != sum(cols[c][n] for c in COUNT_COLUMNS[1:])]
    if bad:
        raise ValueError(f"Nomis: {len(bad)} rows where the ages don't sum to the total")
    n = len(rows)
    years = [int(r[0]) for r in rows]
    print(f"  Nomis NM_2002_1: {n} LA-years, mid-{min(years)} to mid-{max(years)}")
    return pa.table({
        "source": pa.repeat("Nomis NM_2002_1", n), "source_file": pa.repeat(path.name, n),
        "sheet": pa.nulls(n, pa.string()), "source_row": pa.array(range(1, n + 1), pa.int32()),
        "published": pa.repeat(published, n), "mid_year": pa.array(years, pa.int32()),
        "area_type": pa.repeat("lad", n), "area_code": [r[2] for r in rows], "area_name": [r[1] for r in rows],
        "lad_code": [r[2] for r in rows], "lad_vintage": pa.repeat("2023", n),
        "lad_2023_code": [r[2] for r in rows], "lad_name": [r[1] for r in rows],
        **{c: pa.array(cols[c], pa.int32()) for c in COUNT_COLUMNS}}, schema=SCHEMA), max(years)


def upload(edition, raw_path, table):
    files_prefix = f"{FILES_PREFIX}/edition={edition}/"
    table_prefix = f"{TABLE}/edition={edition}/"
    delete_folder_from_s3(S3_INCOMING_BUCKET, files_prefix)
    delete_folder_from_s3(S3_INCOMING_BUCKET, table_prefix)
    load_file_to_s3(str(raw_path), S3_INCOMING_BUCKET, files_prefix + raw_path.name)
    out = raw_path.with_suffix(".parquet")
    table = table.sort_by([("mid_year", "ascending"), ("source_row", "ascending")])
    pq.write_table(table, out, compression="snappy")
    load_file_to_s3(str(out), S3_INCOMING_BUCKET, table_prefix + out.name)
    add_glue_partition("edition", edition, TABLE, "incoming", ATHENA_RESULTS_BUCKET)


def load_ons(area_type, edition, tmp):
    url, published = ons_edition(area_type, edition)
    path = tmp / url.rsplit("/", 1)[1]
    print(f"Downloading {area_type} {edition} ({published}): {path.name}")
    path.write_bytes(get(url).content)
    upload(f"{area_type}-{edition}", path, parse_ons(path, area_type, edition, published))


def load_nomis(tmp):
    path = tmp / "nomis_nm_2002_1_lad.csv"
    print("Downloading Nomis NM_2002_1 (LA single year of age)")
    path.write_bytes(get(NOMIS_URL, params=NOMIS_PARAMS).content)
    if path.read_bytes()[:6] == b"Error:":
        raise RuntimeError(path.read_text()[:200])
    table, latest = parse_nomis(path, date.today().isoformat())
    upload(f"lad-nomis-to-mid{latest}", path, table)


# --- lake and checks -------------------------------------------------------------------------------------------

def build_lake():
    print(f"Building lake.{LAKE_TABLE}")
    delete_folder_from_s3(S3_LAKE_BUCKET, f"{LAKE_TABLE}/")
    run_athena_statement((SQL_DIR / f"lake_{LAKE_TABLE}.sql").read_text(), "lake", ATHENA_RESULTS_BUCKET,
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

    counts = q(f"""
        with picked as (
            select area_type, mid_year, max_by(edition, published || edition) as edition
            from incoming.{TABLE} group by 1, 2)
        select area_type, mid_year, l.edition, l.areas, i.areas as areas_incoming, l.rows_, l.population,
               i.population as population_incoming
        from (select area_type, mid_year, edition, count(distinct area_code) as areas, count(*) as rows_,
                     sum(population) as population
              from lake.{LAKE_TABLE} group by 1, 2, 3) l
        join (select area_type, mid_year, edition, count(*) as areas, sum(i.total) as population
              from incoming.{TABLE} i join picked p using (area_type, mid_year, edition) group by 1, 2, 3) i
          using (area_type, mid_year)
        order by 1, 2""")
    print_rows("Areas and population per mid-year, lake vs incoming (the edition picked)", counts)
    if any(r["areas"] != r["areas_incoming"] or r["population"] != r["population_incoming"]
           or int(r["rows_"]) != int(r["areas"]) * 182 for r in counts):
        failures.append("lake areas/population differ from incoming, or not 182 rows per area")

    dupes = q(f"""select count(*) as n from (select area_type, area_code, mid_year, sex, age
                  from lake.{LAKE_TABLE} group by 1, 2, 3, 4, 5 having count(*) > 1)""")
    print_rows("Duplicate keys (area_type, area_code, mid_year, sex, age)", dupes)
    if dupes[0]["n"] != "0":
        failures.append("duplicate keys")

    negative = q(f"select count_if(population < 0) as negative, count_if(population is null) as nulls "
                 f"from lake.{LAKE_TABLE}")
    print_rows("Negative or null estimates", negative)
    if negative[0]["negative"] != "0" or negative[0]["nulls"] != "0":
        failures.append("negative or null estimates")

    sums = q(f"""
        with la as (select mid_year, lad_2023_code, sex, age, population from lake.{LAKE_TABLE}
                    where area_type = 'lad'),
             small as (select area_type, mid_year, lad_2023_code, sex, age, sum(population) as population
                       from lake.{LAKE_TABLE} where area_type in ('lsoa', 'msoa') group by 1, 2, 3, 4, 5)
        select s.area_type, mid_year, count(*) as la_cells, count(l.population) as matched,
               count_if(s.population <> l.population) as cells_differ,
               max(abs(s.population - l.population)) as max_abs_diff,
               sum(s.population) as small_area_total, sum(l.population) as la_total
        from small s left join la l using (mid_year, lad_2023_code, sex, age)
        group by 1, 2 order by 1, 2""")
    print_rows("LSOA and MSOA sums vs the published LA estimates (cells = LA x sex x age)", sums)
    if any(r["matched"] != r["la_cells"] or r["cells_differ"] != "0" for r in sums):
        print("  WARNING: small-area sums differ from the LA estimates")

    wb = q(f"""
        select mid_year,
               sum(if(area_type = 'lad', population)) as la_published,
               sum(if(area_type = 'lsoa', population)) as lsoa_sum,
               sum(if(area_type = 'msoa', population)) as msoa_sum,
               sum(if(area_type = 'lad' and age = 4, population)) as la_age_4,
               sum(if(area_type = 'lsoa' and age = 4, population)) as lsoa_age_4
        from lake.{LAKE_TABLE} where lad_2023_code = 'E06000037'
        group by 1 order by 1""")
    print_rows("West Berkshire (E06000037): published LA estimate vs LSOA and MSOA sums", wb)
    if any(len({r["la_published"], r["lsoa_sum"], r["msoa_sum"]}) != 1 for r in wb):
        print("  WARNING: West Berkshire sums differ from the published LA estimate")

    if failures:
        raise Exception(f"Quality checks failed: {failures}")
    print("\nHard checks passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lake-only", action="store_true", help="Rebuild the lake table and run checks only")
    parser.add_argument("--checks-only", action="store_true", help="Run the quality checks only")
    args = parser.parse_args()

    if not args.lake_only and not args.checks_only:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for area_type, edition in editions():
                load_ons(area_type, edition, tmp)
                for f in tmp.iterdir():
                    f.unlink()
            load_nomis(tmp)
    if not args.checks_only:
        build_lake()
    quality_checks()


if __name__ == "__main__":
    main()
