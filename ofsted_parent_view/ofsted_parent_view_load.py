"""
Load Ofsted Parent View management information into the lake: for each school with at least 10 submissions in a
period, the number of submissions, the response rate and the percentage of submissions giving each answer to each
Parent View question, for every period Ofsted has published.

Source: gov.uk "Ofsted Parent View: management information"
    https://www.gov.uk/government/statistical-data-sets/ofsted-parent-view-management-information
    (attachments listed through the gov.uk content API). Every attachment is stored byte for byte.

    2014/15 and 2015/16 academic-year files, and January / April / September 2017: national, regional and phase
        summaries only. No school-level data, so nothing is parsed from them.
    January 2018 to September 2025, three a year: xlsx with a "School Level Data" sheet (September 2018 to April 2020
        also published as CSVs, and September 2021 on as "accessible" ODS copies: same data, kept as files only).
    January, April and September 2026: ODS only ("Table_3").
    There are no files for September 2020, January 2021 or April 2021.

Each file covers Parent View submissions received in a window, given on its cover sheet ("between <start> and
<end>"): a rolling 365 days, except the January and April 2020 files (from 2 September 2019, when the questions
changed) and the 2026 files (from 10 November 2025, when they changed again). Questions are kept as published:
question number and text per file, grouped into three question sets (pv2014, pv2019, pv2025). Nothing is mapped
between sets.

Tables:
    s3://dantelore.data.incoming/ofsted_parent_view_files/period=<period>/<file>   source files, byte for byte
    incoming.ofsted_parent_view_values   long: one row per school x period x published answer column, value as
                                         published; partitioned by period (the file's end date, or 2014-15/2015-16)
    lake.parent_view_responses           one row per school x period x question x answer option
    lake.parent_view_schools             one row per school x period: submissions, % recommend, % happy, % safe

Usage:
    python ofsted_parent_view/ofsted_parent_view_load.py
    python ofsted_parent_view/ofsted_parent_view_load.py --lake-only
    python ofsted_parent_view/ofsted_parent_view_load.py --checks-only
"""
import argparse
import datetime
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
TABLE = "ofsted_parent_view_values"
FILES_PREFIX = "ofsted_parent_view_files"
LAKE_TABLES = ["parent_view_responses", "parent_view_schools"]
PAGE = "https://www.gov.uk/api/content/government/statistical-data-sets/ofsted-parent-view-management-information"
USER_AGENT = {"User-Agent": "gov-etl data loader"}
SQL_DIR = Path(__file__).parent

SCHOOL_COLUMNS = ["URN", "School Name", "Local Authority", "Ofsted Region", "Ofsted Phase or Type of Education",
                  "Submissions", "Response Rate"]
CODES = {"[w]", "[z]"}  # [w] no responses to the question from the school; [z] not an option for the question
QUESTION_SET_2019 = datetime.date(2019, 9, 2)
QUESTION_SET_2025 = datetime.date(2025, 11, 10)
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
MONTHS.update({m[:3]: i for m, i in list(MONTHS.items())})


def get(url, **kwargs):
    for attempt in range(6):
        r = requests.get(url, headers=USER_AGENT, timeout=600, **kwargs)
        if r.status_code not in (429, 500, 502, 503, 504):
            r.raise_for_status()
            return r
        time.sleep(10 * (attempt + 1))
    r.raise_for_status()


def parse_date(text):
    m = re.fullmatch(r"(\d{1,2}) ([A-Za-z]+) (\d{4})", text.strip())
    return datetime.date(int(m[3]), MONTHS[m[2].lower()], int(m[1]))


def period_of(title):
    """Partition key from an attachment title: the "as at" date, or the academic year."""
    m = re.search(r"as at\s+(\d{1,2} [A-Za-z]+ \d{4})", title)
    if m:
        return parse_date(m[1]).isoformat()
    m = re.search(r"(\d{4}) to (\d{4}) academic year", title)
    if m:
        return f"{m[1]}-{m[2][2:]}"
    raise ValueError(f"No period in attachment title: {title}")


def attachments():
    """period -> list of (title, url), every attachment on the page."""
    out = {}
    for a in get(PAGE).json()["details"]["attachments"]:
        out.setdefault(period_of(a["title"]), []).append((a["title"].strip(), a["url"]))
    return dict(sorted(out.items()))


def school_file(files):
    """The file school-level data is read from: the xlsx, else the ODS (2026 has only ODS). None before 2018."""
    for ext in (".xlsx", ".ods"):
        found = [u for t, u in files if u.lower().endswith(ext) and "summary_data" not in u.lower()]
        if found:
            return found[0]
    return None


def cover(wb):
    """(period start, period end, published on) from the cover sheet."""
    rows = wb.get_sheet_by_name("Cover").to_python()
    text = {str(r[0]).strip().rstrip(":"): r[1] for r in rows if len(r) > 1 and r[0] not in ("", None)}
    m = re.search(r"between (\d{1,2} [A-Za-z]+ \d{4}) and (\d{1,2} [A-Za-z]+ \d{4})", str(text["Period covered"]))
    published = text["Published on"]
    if isinstance(published, datetime.datetime):
        published = published.date()
    elif isinstance(published, str):
        published = (datetime.datetime.strptime(published.strip(), "%d/%m/%Y").date()
                     if "/" in published else parse_date(published))
    return parse_date(m[1]), parse_date(m[2]), published


def question_set(start, end):
    if start >= QUESTION_SET_2025:
        return "pv2025"
    return "pv2019" if end > QUESTION_SET_2019 + datetime.timedelta(days=7) else "pv2014"


def cell(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else repr(v)
    return str(v).strip()


def norm_option(option):
    o = re.sub(r"\s+", " ", option.strip().rstrip("%").strip())
    o = o.replace("Dont", "Don't").replace("Don’t", "Don't")
    return o[0].upper() + o[1:].lower() if o else o


def parse(period, filename, raw):
    path = Path(tempfile.mkdtemp()) / filename
    path.write_bytes(raw)
    wb = CalamineWorkbook.from_path(str(path))
    start, end, published = cover(wb)
    qset = question_set(start, end)
    sheets = [s for s in ("School Level Data", "Table_3") if s in wb.sheet_names]
    if not sheets:
        return None  # 2017 and earlier: summaries only
    sheet = sheets[0]
    rows = wb.get_sheet_by_name(sheet).to_python()
    hdr_i = next(i for i, r in enumerate(rows[:10]) if cell(r[0]) == "URN")
    header = [cell(c) for c in rows[hdr_i]]
    while header and header[-1] == "":
        header.pop()
    base = [re.sub(r" ?%$", "", h) for h in header[:7]]
    if [b.lower() for b in base] != [c.lower() for c in SCHOOL_COLUMNS]:
        raise ValueError(f"{filename}: unexpected school columns {header[:7]}")
    if len(set(header)) != len(header):
        raise ValueError(f"{filename}: repeated column names")
    # Question texts: the 2026 ODS headers carry them; the xlsx carry them in the title row above the header
    titles = {}
    for c in (rows[0] if hdr_i > 0 else []):
        m = re.match(r"^(Q\d+[a-z]?)\.\s*(.+)$", cell(c))
        if m:
            titles[m[1]] = re.sub(r"\s+", " ", m[2]).strip()
    questions = []
    for h in header[7:]:
        m = re.match(r"^(Q\d+[a-z]?)\.\s*(.+):\s*([^:]+)$", h)  # ODS 2026: "Q1. text: Strongly agree %"
        if m:
            qnum, text, option = m[1], re.sub(r"\s+", " ", m[2]).strip(), m[3]
        else:
            m = re.match(r"^(Q\d+[a-z]?) (.+)$", h)  # xlsx: "Q1 Strongly Agree"
            if not m or m[1] not in titles:
                raise ValueError(f"{filename}: can't read question column {h!r}")
            qnum, text, option = m[1], titles[m[1]], m[2]
        questions.append((h, qnum, text, norm_option(option)))
    out = {k: [] for k in ["period_start", "period_end", "published_on", "question_set", "source_file", "sheet",
                           "source_row", "urn", "school_name", "local_authority", "ofsted_region", "ofsted_phase",
                           "submissions", "response_rate", "published_column", "question_number", "question_text",
                           "answer_option", "answer_order", "value"]}
    seen = set()
    numbers = []
    for i, r in enumerate(rows[hdr_i + 1:], start=hdr_i + 2):
        r = list(r) + [""] * (len(header) - len(r))
        if all(cell(c) == "" for c in r):
            continue
        if any(cell(c) != "" for c in r[len(header):]):
            raise ValueError(f"{filename} row {i}: longer than the header")
        urn = cell(r[0])
        if not re.fullmatch(r"\d{5,7}", urn):
            raise ValueError(f"{filename} row {i}: bad URN {urn!r}")
        if urn in seen:
            raise ValueError(f"{filename}: URN {urn} repeated")
        seen.add(urn)
        details = [cell(c) for c in r[1:7]]
        if not re.fullmatch(r"\d+", details[4]):
            raise ValueError(f"{filename} row {i}: submissions {details[4]!r}")
        order = {}
        for (h, qnum, text, option), v in zip(questions, r[7:len(header)]):
            v = cell(v)
            if v and v not in CODES and not re.fullmatch(r"\[w\]+|\d[\[\]w]+", v):
                try:
                    numbers.append(float(v))
                except ValueError:
                    raise ValueError(f"{filename} row {i} {h!r}: value {v!r}")
            order[qnum] = order.get(qnum, 0) + 1
            for k, x in zip(out, [start, end, published, qset, filename, sheet, i, urn, *details[:3],
                                  details[3], details[4], details[5], h, qnum, text, option, order[qnum], v]):
                out[k].append(x)
    is_percent = max(numbers) > 1.0 + 1e-9
    n = len(out["urn"])
    out["value_scale"] = ["percent" if is_percent else "fraction"] * n
    schema = pa.schema([("period_start", pa.date32()), ("period_end", pa.date32()), ("published_on", pa.date32()),
                        ("question_set", pa.string()), ("source_file", pa.string()), ("sheet", pa.string()),
                        ("source_row", pa.int32()), ("urn", pa.string()), ("school_name", pa.string()),
                        ("local_authority", pa.string()), ("ofsted_region", pa.string()),
                        ("ofsted_phase", pa.string()), ("submissions", pa.string()), ("response_rate", pa.string()),
                        ("published_column", pa.string()), ("question_number", pa.string()),
                        ("question_text", pa.string()), ("answer_option", pa.string()), ("answer_order", pa.int32()),
                        ("value", pa.string()), ("value_scale", pa.string())])
    print(f"  {period}: {filename}, {start} to {end}, {qset}, {len(seen)} schools, {len(questions)} answer columns,"
          f" {'percent' if is_percent else 'fraction'}")
    return pa.table(out, schema=schema)


def load():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for period, files in attachments().items():
            files_prefix = f"{FILES_PREFIX}/period={period}/"
            delete_folder_from_s3(S3_INCOMING_BUCKET, files_prefix)
            raws = {}
            for title, url in files:
                name = url.rsplit("/", 1)[-1]
                raws[url] = get(url).content
                (tmp / name).write_bytes(raws[url])
                load_file_to_s3(str(tmp / name), S3_INCOMING_BUCKET, files_prefix + name)
            url = school_file(files)
            table = parse(period, url.rsplit("/", 1)[-1], raws[url]) if url else None
            prefix = f"{TABLE}/period={period}/"
            delete_folder_from_s3(S3_INCOMING_BUCKET, prefix)
            if table is None:
                print(f"  {period}: {len(files)} file(s), no school-level data; stored as files only")
            else:
                out = tmp / f"{TABLE}_{period}.parquet"
                pq.write_table(table, out, compression="snappy")
                load_file_to_s3(str(out), S3_INCOMING_BUCKET, prefix + out.name)
                add_glue_partition("period", period, TABLE, "incoming", ATHENA_RESULTS_BUCKET)
            for p in tmp.iterdir():
                p.unlink()


# --- lake and checks ----------------------------------------------------------------------------------------------

def build_lake():
    for t in LAKE_TABLES:
        print(f"Building lake.{t}")
        delete_folder_from_s3(S3_LAKE_BUCKET, f"{t}/")
        run_athena_statement((SQL_DIR / f"lake_{t}.sql").read_text(), "lake", ATHENA_RESULTS_BUCKET,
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
    per_period = q("""
        select period, min(period_start) as period_start, max(period_end) as period_end, max(period_basis) as basis,
               max(question_set) as question_set, count(*) as schools, sum(submissions) as submissions,
               min(submissions) as min_submissions, count_if(below_response_threshold) as below_threshold,
               round(avg(pct_recommend), 1) as avg_pct_recommend
        from lake.parent_view_schools group by 1 order by 1""")
    print_rows("Schools per period", per_period)
    inc = q(f"select period, count(distinct urn) as urns from incoming.{TABLE} group by 1 order by 1")
    if [(r["period"], r["urns"]) for r in inc] != [(r["period"], r["schools"]) for r in per_period]:
        failures.append("lake schools per period differ from incoming")
    dupes = q("""select (select count(*) from (select period, urn from lake.parent_view_schools group by 1, 2 having count(*) > 1))
                      + (select count(*) from (select period, urn, question_id, answer_option from lake.parent_view_responses
                                               group by 1, 2, 3, 4 having count(*) > 1)) as n""")
    print_rows("Duplicate keys (schools: period x URN; responses: period x URN x question x option)", dupes)
    if dupes[0]["n"] != "0":
        failures.append("duplicate keys")
    zero = q("select count(*) as n from lake.parent_view_responses where value_flag is not null and pct is not null")
    if zero[0]["n"] != "0":
        failures.append("a flagged value has a number")
    print_rows("Flagged answer values (pct null)", q("""
        select question_set, value_flag, count(*) as answer_values, count(distinct concat(period, urn, question_id)) as school_questions
        from lake.parent_view_responses where value_flag is not null group by 1, 2 order by 1, 2"""))
    sums = q("""
        with s as (
            select period, urn, question_set, question_id, question_number, sum(pct) as total
            from lake.parent_view_responses where pct is not null group by 1, 2, 3, 4, 5
        )
        select question_set, question_id, count(*) as school_periods,
               count_if(total between 98 and 102) as sum_98_102, round(min(total), 1) as min_sum, round(max(total), 1) as max_sum
        from s group by 1, 2 order by 1, cast(regexp_extract(question_id, '_q(\\d+)', 1) as integer), 2""")
    print_rows("Answer percentages summed per school and question (should be about 100; follow-up questions differ)", sums)
    for r in sums:
        if re.search(r"_q(1|2)$", r["question_id"]) and int(r["sum_98_102"]) < 0.99 * int(r["school_periods"]):
            failures.append(f"{r['question_id']}: answer percentages don't sum to about 100")
    print_rows("URNs not in lake.gias_establishments", q("""
        select count(distinct s.urn) as urns, count(distinct case when g.urn is null then s.urn end) as not_found,
               array_join(slice(array_agg(distinct case when g.urn is null then s.urn end), 1, 20), ', ') as examples
        from lake.parent_view_schools s left join lake.gias_establishments g on g.urn = s.urn"""))
    print_rows("West Berkshire (869): schools and submissions per period", q("""
        select period, count(*) as schools, sum(submissions) as submissions, round(avg(pct_recommend), 1) as avg_pct_recommend
        from lake.parent_view_schools where laestab like '869%' group by 1 order by 1"""))
    print_rows("Thatcham schools, latest three periods", q("""
        select s.period, s.urn, s.school_name, s.submissions, s.pct_recommend, s.pct_happy, s.pct_safe
        from lake.parent_view_schools s join lake.gias_establishments e on e.urn = s.urn
        where e.la_code = '869' and e.town = 'Thatcham'
          and s.period in (select distinct period from lake.parent_view_schools order by 1 desc limit 3)
        order by 3, 1"""))
    if failures:
        raise Exception(f"Quality checks failed: {failures}")
    print("\nHard checks passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lake-only", action="store_true", help="Rebuild the lake tables and run checks only")
    parser.add_argument("--checks-only", action="store_true", help="Run the quality checks only")
    args = parser.parse_args()
    if not args.lake_only and not args.checks_only:
        load()
    if not args.checks_only:
        build_lake()
    quality_checks()


if __name__ == "__main__":
    main()
