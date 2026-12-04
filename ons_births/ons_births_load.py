"""
Load ONS live births by mother's usual area of residence, England and Wales, at the smallest geographies ONS
publishes openly (LSOA and MSOA), plus local authorities, into the lake.

Sources:
    Mid-year (1 July to 30 June), user-requested ("ad hoc") ONS data, live births by mid-year adjusted age of mother:
        15357  LSOA (2011 boundaries), mid-year 2000/01 to 2020/21, all / male / female
        2006   LSOA 2011 and LSOA 2021 boundaries, mid-year 2021/22
        2454   LSOA 2011 and LSOA 2021 boundaries, mid-year 2022/23
        3095   LSOA 2021, mid-year 2023/24 (corrected 3 December 2025)
        3760   LSOA 2021, mid-year 2024/25
        1391   local authority (2021 codes), mid-year 1992/93 to 2020/21, and MSOA (2021 boundaries),
               mid-year 2001/02 to 2020/21; all births
        These exclude births where the mother's age wasn't recorded. New mid-year files are ad hoc releases, so
        add them to AD_HOC as ONS publishes them (one a year so far, around November).
    Calendar year, Nomis NM_206_1 "Live births in England and Wales for small geographic areas", all births:
        LSOA and MSOA on 2011 boundaries 2013-2022, on 2021 boundaries 2023 onwards; local authorities (April 2023).

Tables:
    s3://dantelore.data.incoming/ons_births_files/source=<source>/   source files, byte for byte
    incoming.ons_births     every published count, long: one row per area x period x sex x mother's age group
                            as published, partitioned by source
    lake.ons_births         one row per area x period (x boundary vintage), with the Reception entry year;
                            LSOA 2021 rows are also bridged from 2011 LSOAs where the change was exact

Usage:
    python ons_births/ons_births_load.py
    python ons_births/ons_births_load.py --lake-only
"""

import argparse
import csv
import io
import re
import sys
import tempfile
import time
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
FILES_PREFIX = "ons_births_files"
TABLE = "ons_births"
LAKE_TABLE = "ons_births"
SQL_DIR = Path(__file__).parent

ONS_FILE = "https://www.ons.gov.uk/file?uri=/peoplepopulationandcommunity/birthsdeathsandmarriages/livebirths/adhocs/"
# reference -> (page slug / file, published)
AD_HOC = {
    "15357": ("15357birthsbylowerlayersuperoutputarealsoaenglandandwalesmidyearperiods1julyto30june2000to2021/"
              "birthsbylsoamidyear01to21.xlsx", "2022-12-19"),
    "2006": ("2006birthsbylowerlayersuperoutputarealsoainenglandandwalesmidyear2021to2022/birthsbylsoamidyear22.xlsx",
             "2024-04-30"),
    "2454": ("2454birthsbylowerlayersuperoutputarealsoainenglandandwalesmidyear2022to2023/birthsbylsoamidyear23.xlsx",
             "2024-11-01"),
    "3095": ("3095birthsbylowerlayersuperoutputarealsoainenglandandwalesmidyear2023to2024/birthsbylsoamidyear24.xlsx",
             "2025-12-03"),
    "3760": ("3760livebirthsbylowerlayersuperoutputareaslsoasenglandandwalesmidyear2024to2025/"
             "birthsbylsoamidyear25.xlsx", "2026-11-30"),
    "1391": ("1391numbersoflivebirthsbylocalauthorityandmsoaenglandandwalesmidyear1992tomidyear2021/"
             "livebirthsfinal.xlsx", "2023-08-07"),
}
NOMIS_DATA = "https://www.nomisweb.co.uk/api/v01/dataset/NM_206_1.data.csv"
# Nomis geography type -> (area_type, boundary vintage, years with figures)
NOMIS_TYPES = {"TYPE298": ("lsoa", "2011", "2013-2022"), "TYPE151": ("lsoa", "2021", "2023-latest"),
               "TYPE297": ("msoa", "2011", "2013-2022"), "TYPE152": ("msoa", "2021", "2023-latest"),
               "TYPE424": ("lad", "2023", "2013-latest")}
NOMIS_PAGE = 25000
USER_AGENT = {"User-Agent": "gov-etl data loader"}
LSOA_COUNTS = {34753: "2011", 35672: "2021"}
AREA_CODE = {"lsoa": re.compile(r"^[EW]01\d{6}$"), "msoa": re.compile(r"^[EW]02\d{6}$"),
             "lad": re.compile(r"^[EW]0[6-9]\d{6}$")}

SCHEMA = pa.schema([("source_file", pa.string()), ("sheet", pa.string()), ("source_row", pa.int32()),
                    ("published", pa.string()), ("period_type", pa.string()), ("period_label", pa.string()),
                    ("period_end_year", pa.int32()), ("area_type", pa.string()), ("boundary_vintage", pa.string()),
                    ("area_code", pa.string()), ("area_name", pa.string()), ("la_code", pa.string()),
                    ("la_name", pa.string()), ("sex", pa.string()), ("mother_age", pa.string()),
                    ("births", pa.int32()), ("obs_status", pa.string())])


def get(url, **kwargs):
    """GET with retries: the ONS site rate-limits (429)."""
    for attempt in range(6):
        r = requests.get(url, headers=USER_AGENT, timeout=600, **kwargs)
        if r.status_code not in (429, 500, 502, 503, 504):
            r.raise_for_status()
            return r
        time.sleep(10 * (attempt + 1))
    r.raise_for_status()


def count(value, where):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0 or value != int(value):
        raise ValueError(f"{where}: not a count: {value!r}")
    return int(value)


def text(v):
    return re.sub(r"\s+", " ", str(v)).strip()


def contents_sex(wb):
    """Sheet number -> all/male/female, from the Contents sheet's table descriptions."""
    out = {}
    for r in wb.get_sheet_by_name("Contents").to_python():
        m = re.fullmatch(r"(?:Table )?(\d+)(?:\.0)?", text(r[0]))
        if m and len(r) > 1:
            d = text(r[1]).lower()
            out[m[1]] = "female" if "female births" in d else "male" if "male births" in d else "all"
    return out


class Rows:
    """Accumulates incoming rows column by column."""

    def __init__(self):
        self.cols = {f.name: [] for f in SCHEMA}

    def add(self, **row):
        for k in self.cols:
            self.cols[k].append(row.get(k))

    def table(self):
        return pa.table(self.cols, schema=SCHEMA)


def parse_ad_hoc(path, published):
    wb = CalamineWorkbook.from_path(str(path))
    sexes = contents_sex(wb)
    out = Rows()
    for sheet in wb.sheet_names:
        if not re.fullmatch(r"\d+", sheet):
            continue
        rows = wb.get_sheet_by_name(sheet).to_python()
        h = next(i for i, r in enumerate(rows) if text(r[0]) in ("Mid-year", "Period"))
        header = [text(c) for c in rows[h]]
        data = [r for r in rows[h + 1:] if any(text(c) for c in r)]
        code_col = next((i for i, c in enumerate(header) if re.fullmatch(r"(LSOA|MSOA)( ?\d+)? code", c, re.I)),
                        None)
        if code_col is None:
            code_col = next(i for i, c in enumerate(header) if c.lower() == "local authority code")
        code_header = header[code_col].lower()
        area_type = "lsoa" if code_header.startswith("lsoa") else "msoa" if code_header.startswith("msoa") else "lad"
        if area_type == "lsoa":
            m = re.match(r"lsoa ?(\d+)", code_header)
            vintage = {"11": "2011", "21": "2021"}.get(m[1]) if m else LSOA_COUNTS.get(
                len({r[code_col] for r in data if text(r[0]) == text(data[0][0])}))
        elif area_type == "msoa":
            vintage = re.match(r"msoa (\d{4})", code_header)[1]
        else:
            vintage = "2021"  # 1391's LA codes: 2021 LADs (Allerdale etc. still present); checked below
        if vintage is None:
            raise ValueError(f"{path.name} {sheet}: can't tell the boundary vintage")
        la_code = next((i for i, c in enumerate(header) if c.lower() == "local authority code"), None)
        la_name = next((i for i, c in enumerate(header) if c.lower() == "local authority name"), None)
        name_col = next((i for i, c in enumerate(header) if re.fullmatch(r"(LSOA|MSOA)( ?\d+)? name", c, re.I)), None)
        if area_type == "lad":
            name_col = la_name
        ages = [(i, c.replace("Age of mother at birth (years) ", "")) for i, c in enumerate(header)
                if i > max(x for x in (code_col, la_code, la_name, name_col) if x is not None) and c]
        sex = sexes.get(sheet, "all")
        # A few rows with no births carry a period of 0 instead of the sheet's period (2454: 7 LSOAs); give
        # them the sheet's period if every count on the row is zero.
        sheet_period = max(set(text(r[0]) for r in data), key=[text(r[0]) for r in data].count)
        zero_period = 0
        for n, r in enumerate(data, 1):
            period = text(r[0])
            if period in ("0", "0.0") and all(r[i] == 0 for i, _ in ages):
                period = sheet_period
                zero_period += 1
            if m := re.fullmatch(r"(\d{4})(?:\.0)?", period):
                end_year = int(m[1])
            elif m := re.fullmatch(r"(\d{4})-(\d{4})", period):
                end_year = int(m[2])
                if end_year != int(m[1]) + 1:
                    raise ValueError(f"{path.name} {sheet} row {n}: period {period!r}")
            else:
                raise ValueError(f"{path.name} {sheet} row {n}: period {period!r}")
            code = text(r[code_col])
            if not AREA_CODE[area_type].match(code):
                raise ValueError(f"{path.name} {sheet} row {n}: bad area code {code!r}")
            if len(r) > len(header) and any(text(c) for c in r[len(header):]):
                raise ValueError(f"{path.name} {sheet} row {n}: ragged row")
            for i, age in ages:
                out.add(source_file=path.name, sheet=sheet, source_row=n, published=published, period_type="mid_year",
                        period_label=text(r[0]), period_end_year=end_year, area_type=area_type, boundary_vintage=vintage,
                        area_code=code, area_name=text(r[name_col]) if name_col is not None else None,
                        la_code=text(r[la_code]) if la_code is not None else None,
                        la_name=text(r[la_name]) if la_name is not None else None, sex=sex, mother_age=age,
                        births=count(r[i], f"{path.name} {sheet} row {n} {age}"), obs_status=None)
        print(f"  {path.name} sheet {sheet}: {area_type} {vintage} {sex}, {len(data)} rows, mother's age "
              f"{[a for _, a in ages]}" + (f", {zero_period} zero rows with period 0" if zero_period else ""))
    table = out.table()
    if "1391" in path.name or path.name == "livebirthsfinal.xlsx":
        las = set(pa.compute.unique(table.filter(pa.compute.equal(table["area_type"], "lad"))["area_code"]).to_pylist())
        if "E07000026" not in las:  # Allerdale, abolished April 2023
            raise ValueError("1391: LA codes aren't 2021 LADs any more")
    return table


def parse_nomis(tmp):
    out = Rows()
    for geo_type, (area_type, vintage, years) in NOMIS_TYPES.items():
        path = tmp / f"nomis_nm_206_1_{geo_type}.csv"
        with open(path, "w") as f:
            offset = 0
            while True:
                r = get(NOMIS_DATA, params={"geography": geo_type, "time": years, "measures": "20100",
                                            "select": "date_name,geography_code,geography_name,obs_value,obs_status,"
                                                      "obs_status_name",
                                            "recordoffset": offset, "recordlimit": NOMIS_PAGE})
                lines = r.text.splitlines(keepends=True)
                f.writelines(lines if offset == 0 else lines[1:])
                if len(lines) - 1 < NOMIS_PAGE:
                    break
                offset += NOMIS_PAGE
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
        for n, r in enumerate(rows, 1):
            code = r["GEOGRAPHY_CODE"]
            if not AREA_CODE[area_type].match(code):
                raise ValueError(f"{path.name} row {n}: bad area code {code!r}")
            normal = r["OBS_STATUS"] == "A"
            births = count(float(r["OBS_VALUE"]), f"{path.name} row {n}") if normal and r["OBS_VALUE"] != "" else None
            if normal and births is None:
                raise ValueError(f"{path.name} row {n}: no value")
            out.add(source_file=path.name, sheet=None, source_row=n, published=None, period_type="calendar_year",
                    period_label=r["DATE_NAME"], period_end_year=int(r["DATE_NAME"]), area_type=area_type,
                    boundary_vintage=vintage, area_code=code, area_name=r["GEOGRAPHY_NAME"],
                    la_code=code if area_type == "lad" else None, la_name=r["GEOGRAPHY_NAME"] if area_type == "lad" else None,
                    sex="all", mother_age="all", births=births, obs_status=r["OBS_STATUS_NAME"])
        statuses = {}
        for r in rows:
            statuses[(r["DATE_NAME"], r["OBS_STATUS_NAME"])] = statuses.get((r["DATE_NAME"], r["OBS_STATUS_NAME"]), 0) + 1
        print(f"  Nomis {geo_type} ({area_type} {vintage}): {len(rows)} rows {statuses}")
        if any(s != "Normal Value" for _, s in statuses):
            raise ValueError(f"Nomis {geo_type}: unexpected status in the years loaded: {statuses}")
    return out.table(), [tmp / f"nomis_nm_206_1_{t}.csv" for t in NOMIS_TYPES]


def upload(source, raw_paths, table):
    files_prefix = f"{FILES_PREFIX}/source={source}/"
    table_prefix = f"{TABLE}/source={source}/"
    delete_folder_from_s3(S3_INCOMING_BUCKET, files_prefix)
    delete_folder_from_s3(S3_INCOMING_BUCKET, table_prefix)
    for p in raw_paths:
        load_file_to_s3(str(p), S3_INCOMING_BUCKET, files_prefix + p.name)
    out = raw_paths[0].parent / f"{source}.parquet"
    pq.write_table(table, out, compression="snappy")
    load_file_to_s3(str(out), S3_INCOMING_BUCKET, table_prefix + out.name)
    add_glue_partition("source", source, TABLE, "incoming", ATHENA_RESULTS_BUCKET)


def load_all(only=None):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for ref, (file, published) in AD_HOC.items():
            if only and f"ons-adhoc-{ref}" not in only:
                continue
            path = tmp / file.rsplit("/", 1)[1]
            print(f"Downloading ONS ad hoc {ref}: {path.name}")
            path.write_bytes(get(ONS_FILE + file).content)
            upload(f"ons-adhoc-{ref}", [path], parse_ad_hoc(path, published))
        if not only or "nomis-nm_206_1" in only:
            print("Downloading Nomis NM_206_1 (calendar-year births, small areas)")
            table, paths = parse_nomis(tmp)
            upload("nomis-nm_206_1", paths, table)


# --- lake and checks -------------------------------------------------------------------------------------------

def build_lake():
    print(f"Building lake.{LAKE_TABLE}")
    delete_folder_from_s3(S3_LAKE_BUCKET, f"{LAKE_TABLE}/")
    run_athena_statement((SQL_DIR / f"lake_{LAKE_TABLE}.sql").read_text(), "lake", ATHENA_RESULTS_BUCKET,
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

    counts = q(f"""
        select period_type, area_type, boundary_vintage, l.first_year, l.last_year, l.areas, l.rows_,
               l.births, i.births as births_incoming
        from (select period_type, area_type, boundary_vintage, min(period_end_year) as first_year,
                     max(period_end_year) as last_year, count(distinct area_code) as areas, count(*) as rows_,
                     sum(births) as births
              from lake.{LAKE_TABLE} where not is_bridged group by 1, 2, 3) l
        left join (select period_type, area_type, cast(boundary_vintage as integer) as boundary_vintage,
                          sum(births) as births
                   from incoming.{TABLE} where sex = 'all' group by 1, 2, 3) i using (period_type, area_type, boundary_vintage)
        order by 1, 2, 3""")
    print_rows("Published rows per period type, geography and boundary vintage, lake vs incoming", counts)
    if any(r["births"] != r["births_incoming"] for r in counts):
        failures.append("lake births differ from incoming")

    dupes = q(f"""select count(*) as n from (select period_type, period_end_year, area_type, boundary_vintage, area_code
                  from lake.{LAKE_TABLE} group by 1, 2, 3, 4, 5 having count(*) > 1)""")
    print_rows("Duplicate keys (period, area, boundary vintage)", dupes)
    if dupes[0]["n"] != "0":
        failures.append("duplicate keys")

    bad = q(f"""select count_if(births is null) as null_births, count_if(births < 0) as negative,
                       count_if(births_male + births_female <> births) as male_female_not_all
                from lake.{LAKE_TABLE}""")
    print_rows("Null or negative births; rows where male + female <> all", bad)
    if bad[0]["null_births"] != "0" or bad[0]["negative"] != "0":
        failures.append("null or negative births")

    la = q(f"""
        with la as (select period_type, period_end_year, sum(births) as la_births, count(*) as las
                    from lake.{LAKE_TABLE} where area_type = 'lad' group by 1, 2),
             small as (select period_type, period_end_year, area_type, boundary_vintage, sum(births) as births
                       from lake.{LAKE_TABLE} where area_type in ('lsoa', 'msoa') and not is_bridged group by 1, 2, 3, 4)
        select period_type, period_end_year, s.area_type, s.boundary_vintage, s.births, l.la_births,
               s.births - l.la_births as difference
        from small s left join la l using (period_type, period_end_year)
        order by 1, 3, 4, 2""")
    print_rows("England and Wales: LSOA and MSOA sums vs the LA figures, each period", la)

    la_cells = q(f"""
        with la as (select period_type, period_end_year, area_code as la_code, births from lake.{LAKE_TABLE}
                    where area_type = 'lad'),
             small as (select period_type, period_end_year, area_type, boundary_vintage, la_code, sum(births) as births
                       from lake.{LAKE_TABLE} where area_type in ('lsoa', 'msoa') and not is_bridged group by 1, 2, 3, 4, 5)
        select period_type, s.area_type, s.boundary_vintage, count(*) as la_periods, count(l.births) as la_matched,
               count_if(s.births = l.births) as equal, max(abs(s.births - l.births)) as max_abs_diff
        from small s left join la l using (period_type, period_end_year, la_code)
        group by 1, 2, 3 order by 1, 2, 3""")
    print_rows("Per LA and period: small-area sums vs the LA figure (where the LA codes match)", la_cells)

    wb = q(f"""
        select period_type, period_end_year,
               sum(if(area_type = 'lad', births)) as la_published,
               sum(if(area_type = 'lsoa' and boundary_vintage = 2011 and not is_bridged, births)) as lsoa_2011_sum,
               sum(if(area_type = 'lsoa' and boundary_vintage = 2021 and not is_bridged, births)) as lsoa_2021_sum,
               sum(if(area_type = 'lsoa' and is_bridged, births)) as lsoa_2021_bridged_sum,
               sum(if(area_type = 'msoa', births)) as msoa_sum
        from lake.{LAKE_TABLE} where la_code = 'E06000037'
        group by 1, 2 order by 1, 2""")
    print_rows("West Berkshire (E06000037): published LA births vs LSOA and MSOA sums", wb)

    bridge = q(f"""
        with lsoa_map as (select code_2011, code_2021, change_indicator from incoming.ons_census_area_lookup_2011_2021
                          where geography_level = 'lsoa'),
             exact_2021 as (select m.code_2021, count(*) as parts from lsoa_map m
                            join (select code_2011, count(distinct code_2021) as n_2021 from lsoa_map group by 1) s
                              on s.code_2011 = m.code_2011
                            group by 1 having max(s.n_2021) = 1 and count_if(m.change_indicator = 'X') = 0),
             b as (select c.period_type, c.period_end_year, m.code_2021 as area_code, sum(c.births) as births
                   from lake.{LAKE_TABLE} c join lsoa_map m on m.code_2011 = c.area_code
                   join exact_2021 e on e.code_2021 = m.code_2021
                   where c.area_type = 'lsoa' and c.boundary_vintage = 2011
                   group by 1, 2, 3 having count(*) = max(e.parts))
        select b.period_type, b.period_end_year, count(*) as lsoas, count_if(b.births = p.births) as equal,
               sum(abs(b.births - p.births)) as sum_abs_diff, sum(b.births) as bridged, sum(p.births) as published_2021
        from b join lake.{LAKE_TABLE} p on p.period_type = b.period_type and p.period_end_year = b.period_end_year
             and p.area_type = 'lsoa' and p.boundary_vintage = 2021 and not p.is_bridged and p.area_code = b.area_code
        group by 1, 2 order by 1, 2""")
    print_rows("Bridge test: 2011 LSOAs summed to exact 2021 LSOAs vs the published 2021 figures, years with both",
               bridge)

    if failures:
        raise Exception(f"Quality checks failed: {failures}")
    print("\nHard checks passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lake-only", action="store_true", help="Rebuild the lake table and run checks only")
    parser.add_argument("--checks-only", action="store_true", help="Run the quality checks only")
    parser.add_argument("--sources", nargs="*", help="Only these sources, e.g. ons-adhoc-3760 nomis-nm_206_1")
    args = parser.parse_args()

    if not args.lake_only and not args.checks_only:
        load_all(args.sources)
    if not args.checks_only:
        build_lake()
    quality_checks()


if __name__ == "__main__":
    main()
