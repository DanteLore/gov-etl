"""
Load Ofsted's state-funded school inspection outcomes into the lake: every published section 5 / section 8 /
graded / ungraded / monitoring inspection of a state-funded school in England since September 2005, as published in
Ofsted's management information, with each grading scheme's judgements kept under their published names.

Source: gov.uk "State-funded school inspections and outcomes: management information"
    https://www.gov.uk/government/statistical-data-sets/monthly-management-information-ofsteds-school-inspections-outcomes
    (read through the gov.uk content API). Files loaded:
    - "1 September 2005 to 31 August 2015" (xlsx): every section 5 inspection 2005/06-2014/15 (published Dec 2015)
    - "1 September 2015 to 31 August 2019" (csv): every inspection 2015/16-2018/19
    - every monthly "all inspections - year to date published by <date>" csv from 2019/20 on (each holds the
      inspections published in the year so far; the report-card files from January 2026 run on from November 2025)
    - the latest monthly "latest inspections as at <date>" csv: each open school's latest inspections, including
      those of a predecessor URN, with the URN at the time
    Monthly files repeat inspections; the lake keeps each inspection number once, from the latest file that has it.

Tables:
    s3://dantelore.data.incoming/ofsted_inspections_files/source=<source>/<file>   source files, byte for byte
    incoming.ofsted_inspections_values   long: one row per inspection (or school, for the latest file) x published
                                         field, values as published (stripped; whole-number floats from the xlsx
                                         written as integers, dates as yyyy-mm-dd); partitioned by source
    lake.ofsted_inspections              one row per inspection (lake_ofsted_inspections.sql)

Usage:
    python ofsted_inspections/ofsted_inspections_load.py
    python ofsted_inspections/ofsted_inspections_load.py --lake-only
    python ofsted_inspections/ofsted_inspections_load.py --checks-only
"""
import argparse
import csv
import datetime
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
TABLE = "ofsted_inspections_values"
FILES_PREFIX = "ofsted_inspections_files"
PAGE = ("https://www.gov.uk/api/content/government/statistical-data-sets/"
        "monthly-management-information-ofsteds-school-inspections-outcomes")
USER_AGENT = {"User-Agent": "gov-etl data loader"}
SQL_DIR = Path(__file__).parent
FIRST_YEAR_TO_DATE = datetime.date(2019, 10, 1)  # earlier monthly files are 2018/19, covered by the 2015-2019 file
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                      "dec"], 1)}
SCHEMA = pa.schema([("source_kind", pa.string()), ("published_by", pa.string()), ("source_file", pa.string()),
                    ("sheet", pa.string()), ("source_row", pa.int32()), ("urn", pa.string()),
                    ("inspection_number", pa.string()), ("field", pa.string()), ("value", pa.string())])


def get(url, **kwargs):
    for attempt in range(6):
        r = requests.get(url, headers=USER_AGENT, timeout=600, **kwargs)
        if r.status_code not in (429, 500, 502, 503, 504):
            r.raise_for_status()
            return r
        time.sleep(10 * (attempt + 1))
    r.raise_for_status()


def title_date(title):
    m = re.search(r"(?:published by|as at)\s+(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", title)
    if not m:
        return None
    return datetime.date(int(m[3]), MONTHS[m[2][:3].lower()], int(m[1]))


def sources():
    """[(source, kind, published_by, url)] from the gov.uk page."""
    atts = get(PAGE).json()["details"]["attachments"]
    out = []
    for a in atts:
        title, url = " ".join(a.get("title", "").split()), a.get("url", "")
        if "1 September 2005 to 31 August 2015" in title and url.endswith(".xlsx"):
            out.append(("mi-2005-2015", "historic", "2015-12-01", url))
        elif "1 September 2015 to 31 August 2019" in title and url.endswith(".csv"):
            out.append(("mi-2015-2019", "historic", "2020-01-31", url))
        elif re.search(r"all inspections\s*-\s*year to date published by", title, re.I) and url.endswith(".csv"):
            d = title_date(title)
            if d >= FIRST_YEAR_TO_DATE:
                out.append((f"ytd-{d}", "year_to_date", d.isoformat(), url))
    latest = [(title_date(" ".join(a["title"].split())), a["url"]) for a in atts
              if re.search(r"latest inspections as at", a.get("title", ""), re.I) and a.get("url", "").endswith(".csv")]
    d, url = max(latest)
    out.append((f"latest-{d}", "latest", d.isoformat(), url))
    names = [s[0] for s in out]
    dupes = {n for n in names if names.count(n) > 1}
    if dupes:
        raise ValueError(f"More than one file for {dupes}")
    if not any(s[0] == "mi-2005-2015" for s in out) or not any(s[0] == "mi-2015-2019" for s in out):
        raise ValueError("Historic files not found on the page")
    return sorted(out)


def cell(v):
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else repr(v)
    if isinstance(v, datetime.datetime):
        return v.date().isoformat() if v.time() == datetime.time() else v.isoformat(sep=" ")
    if isinstance(v, datetime.date):
        return v.isoformat()
    return str(v).strip()


def read_rows(path):
    """(sheet, header row index, rows) for the inspection table in a file."""
    if path.suffix == ".xlsx":
        wb = CalamineWorkbook.from_path(str(path))
        sheet = next(n for n in wb.sheet_names if re.search(r"inspections", n, re.I))
        rows = [[cell(c) for c in r] for r in wb.get_sheet_by_name(sheet).to_python()]
    else:
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252")
        sheet = ""
        rows = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text))]
    hi = next(i for i, r in enumerate(rows[:20]) if "URN" in r)
    return sheet, hi, rows


def parse(source, kind, published_by, path):
    sheet, hi, rows = read_rows(path)
    header = [h.strip() for h in rows[hi]]
    while header and header[-1] == "":
        header.pop()
    if len(set(header)) != len(header):
        raise ValueError(f"{source}: repeated column names {sorted({h for h in header if header.count(h) > 1})}")
    num_col = next((h for h in header if h.startswith("Inspection number")), None)
    if num_col is None:
        raise ValueError(f"{source}: no inspection number column")
    iu, ii = header.index("URN"), header.index(num_col)
    cols = {k: [] for k in SCHEMA.names}
    problems, seen = [], set()
    n_rows = 0
    for n, r in enumerate(rows[hi + 1:], hi + 2):
        if not any(r):
            continue
        r = r + [""] * (len(header) - len(r))
        if any(r[len(header):]):
            problems.append(f"row {n}: more cells than the header")
            continue
        urn, number = r[iu], r[ii]
        if not re.fullmatch(r"\d{5,7}", urn):
            problems.append(f"row {n}: URN {urn!r}")
        if number in ("", "NULL"):
            number = None
            if kind != "latest":
                problems.append(f"row {n}: no inspection number")
        elif not re.fullmatch(r"\d{4,8}", number):
            problems.append(f"row {n}: inspection number {number!r}")
        key = number if kind != "latest" else urn
        if key in seen:
            problems.append(f"row {n}: repeated {'inspection' if kind != 'latest' else 'URN'} {key}")
        seen.add(key)
        n_rows += 1
        for h, v in zip(header, r):
            if h in ("", "URN", num_col) or v == "":
                continue
            cols["field"].append(h)
            cols["value"].append(v)
            cols["source_row"].append(n)
            cols["urn"].append(urn)
            cols["inspection_number"].append(number)
    if problems:
        raise ValueError(f"{source}: {len(problems)} problems, e.g. {problems[:10]}")
    size = len(cols["field"])
    cols.update(source_kind=[kind] * size, published_by=[published_by] * size, source_file=[path.name] * size,
                sheet=[sheet] * size)
    print(f"  {source}: {n_rows:,} rows, {len(header)} fields, {size:,} values")
    return pa.table(cols, schema=SCHEMA)


def load():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for source, kind, published_by, url in sources():
            name = url.rsplit("/", 1)[-1]
            path = tmp / name
            path.write_bytes(get(url).content)
            table = parse(source, kind, published_by, path)
            files_prefix = f"{FILES_PREFIX}/source={source}/"
            delete_folder_from_s3(S3_INCOMING_BUCKET, files_prefix)
            load_file_to_s3(str(path), S3_INCOMING_BUCKET, files_prefix + name)
            prefix = f"{TABLE}/source={source}/"
            delete_folder_from_s3(S3_INCOMING_BUCKET, prefix)
            out = tmp / f"{TABLE}_{source}.parquet"
            pq.write_table(table, out, compression="snappy")
            load_file_to_s3(str(out), S3_INCOMING_BUCKET, prefix + out.name)
            add_glue_partition("source", source, TABLE, "incoming", ATHENA_RESULTS_BUCKET)
            for p in tmp.iterdir():
                p.unlink()


# --- lake and checks ----------------------------------------------------------------------------------------------

def build_lake():
    print("Building lake.ofsted_inspections")
    delete_folder_from_s3(S3_LAKE_BUCKET, "ofsted_inspections/")
    run_athena_statement((SQL_DIR / "lake_ofsted_inspections.sql").read_text(), "lake", ATHENA_RESULTS_BUCKET,
                         wait_seconds=900)


def q(sql):
    return query_athena(sql, "lake", ATHENA_RESULTS_BUCKET, wait_seconds=600)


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
        select academic_year, grading_scheme, count(*) as inspections, count(distinct urn) as schools,
               count_if(overall_effectiveness is not null) as with_overall_grade,
               count_if(category_of_concern is not null) as with_category, min(inspection_start_date) as first_start,
               max(inspection_start_date) as last_start
        from lake.ofsted_inspections group by 1, 2 order by 1, 2""")
    print_rows("Inspections per academic year and grading scheme", per_year)
    dupes = q("select count(*) as n from (select inspection_number from lake.ofsted_inspections group by 1 having count(*) > 1)")
    print_rows("Duplicate inspection numbers", dupes)
    if dupes[0]["n"] != "0":
        failures.append("duplicate inspection numbers")
    inc = q(f"""select count(distinct inspection_number) as n from incoming.{TABLE}
                where inspection_number is not null""")
    lake = q("select count(*) as n from lake.ofsted_inspections")
    print_rows("Distinct inspections: incoming vs lake", [{"incoming": inc[0]["n"], "lake": lake[0]["n"]}])
    if inc[0]["n"] != lake[0]["n"]:
        failures.append("lake inspections differ from distinct incoming inspection numbers")
    print_rows("Inspections found only in a 'latest inspections' file", q("""
        select source, count(*) as inspections, min(inspection_start_date) as first_start,
               max(inspection_start_date) as last_start, min(publication_date) as first_published,
               max(publication_date) as last_published
        from lake.ofsted_inspections where source like 'latest-%' group by 1 order by 1"""))
    bad = q("""select count_if(inspection_start_date is null) as no_start, count_if(publication_date is null) as no_pub,
                      count_if(publication_date < inspection_start_date) as pub_before_start,
                      count_if(overall_effectiveness not between 1 and 4) as bad_grade
               from lake.ofsted_inspections""")
    print_rows("Dates and grades", bad)
    if bad[0]["no_start"] != "0" or bad[0]["bad_grade"] != "0":
        failures.append("inspections without a start date or with an out-of-range grade")
    print_rows("Inspection URNs vs GIAS, and inspection start within the URN's open period", q("""
        select count(*) as inspections, count_if(e.urn is null) as urn_not_in_gias,
               count_if(e.open_date > i.inspection_start_date) as before_open_date,
               count_if(e.close_date < i.inspection_start_date) as after_close_date,
               count_if(e.urn is not null and e.open_date is null) as gias_no_open_date
        from lake.ofsted_inspections i left join lake.gias_establishments e on e.urn = i.urn"""))
    print_rows("  examples outside the open period", q("""
        select i.urn, i.school_name, i.inspection_number, i.inspection_start_date, e.open_date, e.close_date,
               e.reason_opened
        from lake.ofsted_inspections i join lake.gias_establishments e on e.urn = i.urn
        where e.open_date > i.inspection_start_date or e.close_date < i.inspection_start_date
        order by i.inspection_start_date desc limit 10"""))
    print_rows("Judgement fields by grading scheme (published names)", q("""
        select grading_scheme, k as field, count(*) as inspections
        from lake.ofsted_inspections cross join unnest(map_keys(judgements)) as t(k)
        where grading_scheme in ('eif_2024_no_overall_grade', 'report_card_2025')
        group by 1, 2 order by 1, 3 desc"""))
    print_rows("Current schools whose latest inspection was of a predecessor URN (latest file)", q("""
        select count(*) as inspections, count(distinct u) as current_urns
        from lake.ofsted_inspections cross join unnest(latest_file_current_urns) as t(u)"""))
    print_rows("West Berkshire (869): inspections per year", q("""
        select academic_year, count(*) as inspections, count_if(overall_effectiveness is not null) as graded
        from lake.ofsted_inspections where laestab like '869%' group by 1 order by 1"""))
    print_rows("West Berkshire: Thatcham schools' inspections since 2019", q("""
        select i.urn, i.school_name, i.inspection_start_date, i.inspection_type_grouping, i.overall_effectiveness,
               i.ungraded_outcome, i.grading_scheme
        from lake.ofsted_inspections i join lake.gias_establishments e on e.urn = i.urn
        where e.la_code = '869' and e.town = 'Thatcham' and i.inspection_start_date >= date '2019-09-01'
        order by i.school_name, i.inspection_start_date"""))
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
