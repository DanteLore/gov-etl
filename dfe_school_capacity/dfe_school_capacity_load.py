"""
Load DfE "School capacity" (the SCAP survey: each May, LAs report every state-funded mainstream school's net
capacity and pupils on roll, and forecast pupil numbers by planning area) into the lake: school capacity, LA
pupil forecasts by planning area and NC year group (every vintage), and each school's planning areas.

Sources:
    EES "School capacity" releases 2018/19, 2020/21 onwards (no survey in 2020), via the EES content API: each
        release's ZIP. From each: the school-level capacity file (each release carries the back series from
        2009/10), the national/regional/LA capacity file, and the LA pupil forecasts file (planning area x NC year
        group, actuals for the release's year plus forecasts).
    gov.uk "School capacity: academic year <yyyy> to <yyyy>", surveys 2013-2018: the planning-area forecasts by
        year group (underlying data). Earlier forecasts (2011, 2012) are by pre-2009 county district, not
        planning area, and are kept as raw files only.
    PAN (published admission numbers) isn't published in any SCAP release.

Survey (May) year Y -> the academic year (Y-1)/Y the actuals are for. EES release slug "2024-25" = May 2025 survey.

Tables:
    s3://dantelore.data.incoming/dfe_school_capacity_files/release=<release>/   source files, byte for byte
    incoming.dfe_school_capacity_school      school-level capacity rows as published (strings, names lined up
                                             across releases), partitioned by release
    incoming.dfe_school_capacity_la          national, regional and LA capacity rows, partitioned by release
    incoming.dfe_school_capacity_forecasts   pupil forecasts and actuals, long: one row per area x year group x
                                             time period as published, partitioned by release
    lake.dfe_school_capacity                 one row per school x SCAP year (latest release)
    lake.dfe_school_capacity_forecasts       one row per area x phase x forecast vintage x year forecast x year
                                             group, with the outturn alongside
    lake.dfe_school_planning_areas           one row per school x SCAP year: its primary and secondary planning areas

Usage:
    python dfe_school_capacity/dfe_school_capacity_load.py
    python dfe_school_capacity/dfe_school_capacity_load.py --lake-only
    python dfe_school_capacity/dfe_school_capacity_load.py --checks-only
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
from python_calamine import CalamineWorkbook

sys.path.insert(0, str(Path(__file__).parent.parent))

from helpers.aws import (load_file_to_s3, add_glue_partition, delete_folder_from_s3, run_athena_statement,
                         query_athena)

S3_INCOMING_BUCKET = "dantelore.data.incoming"
S3_LAKE_BUCKET = "dantelore.data.lake"
ATHENA_RESULTS_BUCKET = "dantelore.queryresults"
FILES_PREFIX = "dfe_school_capacity_files"
SCHOOL_TABLE = "dfe_school_capacity_school"
LA_TABLE = "dfe_school_capacity_la"
FORECAST_TABLE = "dfe_school_capacity_forecasts"
LAKE_TABLES = ["dfe_school_capacity", "dfe_school_capacity_forecasts", "dfe_school_planning_areas"]
SQL_DIR = Path(__file__).parent

CONTENT_API = "https://content.explore-education-statistics.service.gov.uk/api"
PUBLICATION = "school-capacity"
GOVUK_API = "https://www.gov.uk/api/content/government/"
# survey (May) year -> (gov.uk page, attachment URL pattern for the planning-area forecasts, member inside a ZIP)
GOVUK_FORECASTS = {
    2011: ("statistics/school-capacity-academic-year-2010-to-2011", r"all_20district_20forecasts.*\.csv$", None),
    2012: ("statistics/school-capacity-academic-year-2011-to-2012", r"sfr01-2013ud\.zip$", None),
    2013: ("publications/school-capacity-academic-year-2012-to-2013", r"Planning_Area_Forecast.*\.xlsx$", None),
    2014: ("publications/school-capacity-academic-year-2013-to-2014", r"Forecasts_Underlying_data\.xlsx$", None),
    2015: ("publications/school-capacity-academic-year-2014-to-2015", r"underlying_data\.ods$", "UD2"),
    2016: ("publications/school-capacity-academic-year-2015-to-2016", r"SCAP_2016_Underlying_data\.zip$",
           "UD2_forecasts.csv"),
    2017: ("statistics/school-capacity-academic-year-2016-to-2017", r"SCAP_underlying_data\.zip$",
           "SCAP_UD2_forecasts.xlsx"),
    2018: ("statistics/school-capacity-academic-year-2017-to-2018", r"Main_tables_underlying_data_\.zip$",
           "School_capacity_main_tables_UD2_forecasts_v2.xlsx"),
}
PARSED_GOVUK = range(2013, 2019)  # planning area x year group; 2011-2012 are by district, raw only
USER_AGENT = {"User-Agent": "gov-etl data loader"}

# Column names as published -> our names (the 2024/25 release added _count / _percent suffixes)
RENAME = {"pupils_on_roll_count": "pupils_on_roll", "primary_capacity_count": "primary_capacity",
          "secondary_capacity_count": "secondary_capacity", "pupils_over_capacity_count": "pupils_over_capacity",
          "pupils_over_capacity_percent": "percent_pupils_over_capacity", "unfilled_places_count": "unfilled_places",
          "unfilled_places_percent": "percent_unfilled_places", "school_main_phase": "education_phase",
          "school_count": "count_schools", "school_at_or_over_capacity_count": "at_or_over_capacity_schools",
          "school_at_or_over_capacity_percent": "percent_at_or_over_capacity_schools",
          "school_under_capacity_count": "under_capacity_schools",
          "school_under_capacity_percent": "percent_under_capacity_schools", "planning_area_phase": "education_phase"}
SCHOOL_COLUMNS = ["time_period", "region_code", "region_name", "old_la_code", "new_la_code", "la_name",
                  "primary_planning_area_code", "secondary_planning_area_code", "school_laestab", "school_urn",
                  "school_name", "education_phase", "school_phase", "school_places", "pupils_on_roll",
                  "primary_capacity", "secondary_capacity", "pupils_over_capacity", "percent_pupils_over_capacity",
                  "unfilled_places", "percent_unfilled_places"]
SCHOOL_NUMERIC = ["school_places", "pupils_on_roll", "primary_capacity", "secondary_capacity", "pupils_over_capacity",
                  "percent_pupils_over_capacity", "unfilled_places", "percent_unfilled_places"]
LA_COLUMNS = ["time_period", "geographic_level", "region_code", "region_name", "old_la_code", "new_la_code", "la_name",
              "education_phase", "count_schools", "school_places", "pupils_on_roll", "at_or_over_capacity_schools",
              "pupils_over_capacity", "under_capacity_schools", "unfilled_places", "percent_unfilled_places"]
FORECAST_COLUMNS = ["source_file", "source_row", "survey_year", "geographic_level", "region_code", "old_la_code",
                    "new_la_code", "la_name", "planning_area_code", "planning_area_name", "education_phase",
                    "nc_year_group", "time_period", "value_label", "pupils", "forecast_hdc_places",
                    "forecast_hif_places"]
KNOWN_CODES = {"x", "z", "c", "u", "low", ":", ""}
NUMBER = re.compile(r"^-?\d+(\.\d+)?$")


def get(url, **kwargs):
    for attempt in range(6):
        r = requests.get(url, headers=USER_AGENT, timeout=600, **kwargs)
        if r.status_code not in (429, 500, 502, 503, 504):
            r.raise_for_status()
            return r
        time.sleep(10 * (attempt + 1))
    r.raise_for_status()


def check_codes(rows, columns, where):
    """Every value in a numeric column must be a number or a known code."""
    bad = {(c, r[c]) for r in rows for c in columns if c in r and not NUMBER.match(r[c]) and r[c] not in KNOWN_CODES}
    if bad:
        raise ValueError(f"{where}: unknown codes {sorted(bad)[:10]}")


# --- EES ---------------------------------------------------------------------------------------------------------

def ees_releases():
    r = get(f"{CONTENT_API}/publications/{PUBLICATION}/releases", params={"pageSize": 50}).json()
    items = r["results"] if isinstance(r, dict) else r
    return sorted(x["slug"] for x in items)


def read_csv(data):
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    header = [RENAME.get(h.strip(), h.strip()) for h in rows[0]]
    out = []
    for n, r in enumerate(rows[1:], 1):
        if not any(c.strip() for c in r):
            continue
        if len(r) != len(header):
            raise ValueError(f"ragged row {n}")
        out.append(dict(zip(header, (c.strip() for c in r))))
    return header, out


def load_ees_release(slug, tmp):
    rv = get(f"{CONTENT_API}/publications/{PUBLICATION}/releases/{slug}/data-content").json()["releaseVersionId"]
    print(f"Downloading EES release {slug}")
    z = zipfile.ZipFile(io.BytesIO(get(f"{CONTENT_API}/releases/{rv}/files",
                                       params={"fromPage": "ReleaseDownloads"}).content))
    names = z.namelist()

    def pick(pattern, exclude=r"(sixth|special|national[-_]only|_national\.csv|capacity_national_)"):
        hits = [n for n in names if re.search(pattern, n.rsplit("/", 1)[-1], re.I) and not re.search(exclude, n, re.I)
                and n.startswith("data/")]
        return hits

    school_files = pick(r"capacity.*\.csv$")
    forecast_files = pick(r"forecast.*pupils.*\.csv$|pupil-forecast.*\.csv$")
    if not school_files or len(forecast_files) != 1:
        raise ValueError(f"{slug}: unexpected files {names}")
    raw = school_files + forecast_files + [n for n in names if n.startswith("data-guidance/")]

    schools, las = [], []
    for name in school_files:
        header, rows = read_csv(z.read(name))
        check_codes(rows, SCHOOL_NUMERIC + LA_COLUMNS[8:], f"{slug} {name}")
        for r in rows:
            r["source_file"] = name.rsplit("/", 1)[-1]
        schools += [r for r in rows if r.get("geographic_level") == "School"]
        las += [r for r in rows if r.get("geographic_level") in ("National", "Regional", "Local authority")]
    for r in schools:
        if not re.fullmatch(r"\d{7}", r["school_laestab"]):
            raise ValueError(f"{slug}: bad LAESTAB {r['school_laestab']!r}")
    header, frows = read_csv(z.read(forecast_files[0]))
    value_col = next(h for h in header if h.startswith("pupil_forecast"))
    actual_year = re.search(r"(\d{6})_actuals", value_col)[1]
    check_codes(frows, [value_col, "forecast_hdc_places", "forecast_hif_places"], f"{slug} forecasts")
    survey_year = int(actual_year[:4]) + 1
    forecasts = [{"source_file": forecast_files[0].rsplit("/", 1)[-1], "source_row": n, "survey_year": survey_year,
                  **{c: r.get(c) for c in FORECAST_COLUMNS if c in r}, "value_label": value_col,
                  "pupils": r[value_col]} for n, r in enumerate(frows, 1)]
    print(f"  {slug}: {len(schools)} school rows, {len(las)} national/regional/LA rows, "
          f"{len(forecasts)} forecast rows (survey May {survey_year})")

    files = []
    for name in raw:
        p = tmp / name.rsplit("/", 1)[-1]
        p.write_bytes(z.read(name))
        files.append(p)
    tables = {
        SCHOOL_TABLE: rows_table(schools, SCHOOL_COLUMNS + ["source_file"]),
        LA_TABLE: rows_table(las, LA_COLUMNS + ["source_file"]),
        FORECAST_TABLE: forecast_table(forecasts),
    }
    upload(f"ees-{slug}", files, tables, tmp)


def rows_table(rows, columns):
    return pa.table({c: pa.array([r.get(c) for r in rows], pa.string()) for c in columns})


def forecast_table(rows):
    return pa.table({c: pa.array([r.get(c) for r in rows], pa.int32() if c in ("source_row", "survey_year")
                                 else pa.string()) for c in FORECAST_COLUMNS})


# --- gov.uk ------------------------------------------------------------------------------------------------------

def govuk_file(survey_year, tmp):
    page, pattern, member = GOVUK_FORECASTS[survey_year]
    attachments = get(GOVUK_API + page).json()["details"]["attachments"]
    urls = [a["url"] for a in attachments if re.search(pattern, a.get("url", ""))]
    if len(urls) != 1:
        raise ValueError(f"{survey_year}: expected one attachment matching {pattern}, got {urls}")
    path = tmp / urls[0].rsplit("/", 1)[1]
    path.write_bytes(get(urls[0]).content)
    return path, member


def year_label(text):
    """'Actuals 2012/13', 'Forecast Year 2013/14', '2015/16 forecast', 'actual_1516', 'forecast_ 2017/18' ->
    ('actual'|'forecast', '201213')."""
    t = str(text).strip().lower().replace(" ", "")
    kind = "actual" if "actual" in t else "forecast" if "forecast" in t else None
    if m := re.search(r"(\d{4})/(\d{2})", t):
        return kind, m[1] + m[2]
    if m := re.search(r"_(\d{2})(\d{2})$", t):
        return kind, "20" + m[1] + m[2]
    return kind, None


def year_group(v):
    s = str(v).strip()
    if s.upper() == "R":
        return "R"
    if re.fullmatch(r"\d+(\.0)?", s):
        return str(int(float(s)))
    raise ValueError(f"year group {v!r}")


def num(v):
    if v is None or str(v).strip() == "":
        return ""
    f = float(v)
    return str(int(f)) if f == int(f) else str(f)


def code(v):
    """LA / planning area code: '869.0' -> '869'; non-numeric codes (Manchester's 2013 '352SRF1') as published."""
    s = str(v).strip()
    return num(s) if re.fullmatch(r"\d+(\.0)?", s) else s


def parse_govuk(survey_year, path, member):
    """Planning-area forecasts, 2013-2018 surveys -> forecast rows (strings as published, numbers tidied of '.0')."""
    if path.suffix == ".zip":
        z = zipfile.ZipFile(path)
        name = next(n for n in z.namelist() if n.endswith(member))
        data = z.read(name)
        if name.endswith(".csv"):
            rows = list(csv.reader(io.StringIO(data.decode("latin-1"))))
        else:
            inner = path.parent / member
            inner.write_bytes(data)
            wb = CalamineWorkbook.from_path(str(inner))
            rows = wb.get_sheet_by_name(wb.sheet_names[0]).to_python()
        source_file = f"{path.name}/{member}"
    else:
        wb = CalamineWorkbook.from_path(str(path))
        rows = wb.get_sheet_by_name(member or wb.sheet_names[0]).to_python()
        source_file = path.name + (f"/{member}" if member else "")
    out = []
    h = next(i for i, r in enumerate(rows) if [str(c).strip() for c in r[:3]] in (["LA Number", "LA Name", "Planning\nArea Code"],
                                                                                    ["LA", "LAName", "Area Code"],
                                                                                    ["LA", "LAname", "Area Code"]))
    header = [str(c).strip() for c in rows[h]]
    if "YearGroup" in header[4] or header[4].startswith("YearGroup"):
        # Long-ish: one row per area and year group, a column per year
        years = [(i, *year_label(c)) for i, c in enumerate(header) if i > 4 and c]
        if any(k is None or y is None for _, k, y in years):
            raise ValueError(f"{survey_year}: can't read year columns {header}")
        for n, r in enumerate(rows[h + 1:], 1):
            if not str(r[0]).strip():
                continue
            yg = year_group(r[4])
            for i, kind, y in years:
                out.append(govuk_row(source_file, n, survey_year, r, yg, y, header[i], r[i]))
    else:
        # Wide: a block of 14 year-group columns (R, 1-13) per year, labelled in the row above
        labels = rows[h - 1]
        current = None
        cols = []
        for i, c in enumerate(header):
            if str(labels[i]).strip():
                current = (str(labels[i]).strip(), *year_label(labels[i]))
            if i >= 4 and str(c).strip():
                if current is None or current[2] is None:
                    raise ValueError(f"{survey_year}: no year label for column {i}")
                cols.append((i, year_group(c), current))
        for n, r in enumerate(rows[h + 1:], 1):
            if not re.fullmatch(r"\d+(\.0)?", str(r[0]).strip()):
                continue  # footnotes
            for i, yg, (label, kind, y) in cols:
                out.append(govuk_row(source_file, n, survey_year, r, yg, y, label, r[i]))
    bad = {o["pupils"] for o in out if not NUMBER.match(o["pupils"]) and o["pupils"] not in KNOWN_CODES}
    if bad:
        raise ValueError(f"{survey_year}: unknown values {sorted(bad)[:10]}")
    areas = {o["planning_area_code"] for o in out}
    bad = sorted(a for a in areas if not re.fullmatch(r"\d{3}[0-9A-Z]{4}", a))
    if bad:
        raise ValueError(f"{survey_year}: bad planning area codes {bad[:5]}")
    print(f"  gov.uk {survey_year}: {len(out)} values, {len(areas)} planning areas, "
          f"years {sorted({o['time_period'] for o in out})}")
    return out


def govuk_row(source_file, n, survey_year, r, yg, time_period, label, value):
    return {"source_file": source_file, "source_row": n, "survey_year": survey_year,
            "geographic_level": "Planning area", "old_la_code": code(r[0]), "la_name": str(r[1]).strip(),
            "planning_area_code": code(r[2]), "planning_area_name": str(r[3]).strip(), "nc_year_group": yg,
            "time_period": time_period, "value_label": label, "pupils": num(value) if str(value).strip() else ""}


def load_govuk(survey_year, tmp):
    print(f"Downloading gov.uk SCAP {survey_year} forecasts")
    path, member = govuk_file(survey_year, tmp)
    tables = {}
    if survey_year in PARSED_GOVUK:
        tables[FORECAST_TABLE] = forecast_table(parse_govuk(survey_year, path, member))
    upload(f"govuk-{survey_year}", [path], tables, tmp)


# --- upload ------------------------------------------------------------------------------------------------------

def upload(release, files, tables, tmp):
    files_prefix = f"{FILES_PREFIX}/release={release}/"
    delete_folder_from_s3(S3_INCOMING_BUCKET, files_prefix)
    for p in files:
        load_file_to_s3(str(p), S3_INCOMING_BUCKET, files_prefix + p.name)
    for table in (SCHOOL_TABLE, LA_TABLE, FORECAST_TABLE):
        prefix = f"{table}/release={release}/"
        delete_folder_from_s3(S3_INCOMING_BUCKET, prefix)
        if table in tables and tables[table].num_rows:
            out = tmp / f"{table}_{release}.parquet"
            pq.write_table(tables[table], out, compression="snappy")
            load_file_to_s3(str(out), S3_INCOMING_BUCKET, prefix + out.name)
            add_glue_partition("release", release, table, "incoming", ATHENA_RESULTS_BUCKET)
    for p in tmp.iterdir():
        p.unlink()


def load_all():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for slug in ees_releases():
            load_ees_release(slug, tmp)
        for year in GOVUK_FORECASTS:
            load_govuk(year, tmp)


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
        select scap_year, count(*) as school_rows, count(distinct laestab) as schools, sum(net_capacity) as capacity,
               sum(pupils_on_roll) as pupils_on_roll, count_if(cardinality(suppression_codes) > 0) as rows_with_codes,
               max(release) as release
        from lake.dfe_school_capacity group by 1 order by 1""")
    print_rows("Schools per SCAP year (latest release)", counts)
    inc = q(f"""select time_period, count(*) as n from incoming.{SCHOOL_TABLE}
                where release = (select max(release) from incoming.{SCHOOL_TABLE} where release like 'ees-%')
                group by 1 order by 1""")
    if [r["n"] for r in inc] != [r["school_rows"] for r in counts]:
        failures.append("lake school rows differ from the latest incoming release")

    dupes = q("""select count(*) as n from (select scap_year, laestab, education_phase, primary_planning_area_code,
                 secondary_planning_area_code from lake.dfe_school_capacity group by 1, 2, 3, 4, 5 having count(*) > 1)""")
    print_rows("Duplicate keys (SCAP year, LAESTAB, phase, planning areas)", dupes)
    if dupes[0]["n"] != "0":
        failures.append("duplicate school rows")

    la = q(f"""
        with s as (select scap_year, old_la_code, education_phase, sum(net_capacity) as capacity,
                          sum(pupils_on_roll) as nor, count(*) as schools
                   from lake.dfe_school_capacity group by 1, 2, 3),
             l as (select concat(substr(time_period, 1, 4), '/', substr(time_period, 5, 2)) as scap_year, old_la_code,
                          education_phase, try_cast(school_places as bigint) as capacity,
                          try_cast(pupils_on_roll as bigint) as nor, try_cast(count_schools as bigint) as schools
                   from incoming.{LA_TABLE}
                   where release = (select max(release) from incoming.{LA_TABLE}) and geographic_level = 'Local authority')
        select scap_year, count(*) as la_phases, count(l.capacity) as matched,
               count_if(s.capacity = l.capacity) as capacity_equal, count_if(s.nor = l.nor) as nor_equal,
               count_if(s.schools = l.schools) as schools_equal, max(abs(s.capacity - l.capacity)) as max_capacity_diff
        from s left join l using (scap_year, old_la_code, education_phase)
        group by 1 order by 1""")
    print_rows("School capacity and pupils on roll summed to LA vs the published LA figures (latest release)", la)

    vint = q("""
        select forecast_made_survey_year, area_type, count(distinct area_code) as areas,
               min(forecast_for_year) as first_year, max(forecast_for_year) as last_year, count(*) as rows_,
               count_if(pupils is null) as null_pupils, count(actual_pupils) as with_outturn
        from lake.dfe_school_capacity_forecasts group by 1, 2 order by 1, 2""")
    print_rows("Forecast vintages", vint)

    fdupes = q("""select count(*) as n from (select forecast_made_survey_year, area_type, area_code, education_phase,
                  forecast_for_year, nc_year_group from lake.dfe_school_capacity_forecasts group by 1, 2, 3, 4, 5, 6
                  having count(*) > 1)""")
    print_rows("Duplicate forecast keys", fdupes)
    if fdupes[0]["n"] != "0":
        failures.append("duplicate forecast rows")

    actual = q("""
        select a.forecast_made_survey_year, count(*) as pa_year_groups,
               count_if(a.pupils = a.actual_pupils) as equal_to_outturn_column,
               count(s.nor) as with_school_sum, count_if(a.pupils = s.nor) as equal_to_school_nor
        from lake.dfe_school_capacity_forecasts a
        left join (select scap_year_end, primary_planning_area_code as area_code, sum(pupils_on_roll) as nor
                   from lake.dfe_school_capacity where education_phase = 'Primary' group by 1, 2) s
          on s.scap_year_end = a.forecast_for_year_end and s.area_code = a.area_code
             and a.nc_year_group = 'Primary total'
        where a.is_actual and a.area_type = 'planning_area'
        group by 1 order by 1""")
    print_rows("Actuals: each vintage's 'actual' rows vs the outturn column; primary totals vs summed school NOR", actual)

    sums = q("""
        with pa as (select forecast_made_survey_year, old_la_code, education_phase, forecast_for_year, nc_year_group,
                           sum(pupils) as pupils
                    from lake.dfe_school_capacity_forecasts where area_type = 'planning_area' group by 1, 2, 3, 4, 5),
             la as (select forecast_made_survey_year, old_la_code, education_phase, forecast_for_year, nc_year_group, pupils
                    from lake.dfe_school_capacity_forecasts where area_type = 'la')
        select forecast_made_survey_year, count(*) as la_cells, count_if(pa.pupils = la.pupils) as equal,
               max(abs(pa.pupils - la.pupils)) as max_abs_diff
        from la join pa using (forecast_made_survey_year, old_la_code, education_phase, forecast_for_year, nc_year_group)
        group by 1 order by 1""")
    print_rows("Forecasts: planning areas summed vs the LA rows (EES vintages)", sums)

    wb = q("""
        select scap_year, primary_planning_area_code, count(*) as schools, sum(net_capacity) as capacity,
               sum(pupils_on_roll) as pupils_on_roll
        from lake.dfe_school_capacity
        where old_la_code = '869' and education_phase = 'Primary' and scap_year in ('2009/10', '2018/19', '2024/25')
        group by 1, 2 order by 2, 1""")
    print_rows("West Berkshire primary schools by planning area", wb)
    wbf = q("""
        select forecast_made_survey_year, forecast_for_year, pupils, actual_pupils
        from lake.dfe_school_capacity_forecasts
        where area_code = '8691004' and nc_year_group = 'R'
        order by 1, 2""")
    print_rows("Thatcham planning area (8691004): Reception forecasts by vintage, with outturn", wbf)

    if failures:
        raise Exception(f"Quality checks failed: {failures}")
    print("\nHard checks passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lake-only", action="store_true", help="Rebuild the lake tables and run checks only")
    parser.add_argument("--checks-only", action="store_true", help="Run the quality checks only")
    args = parser.parse_args()

    if not args.lake_only and not args.checks_only:
        load_all()
    if not args.checks_only:
        build_lake()
    quality_checks()


if __name__ == "__main__":
    main()
