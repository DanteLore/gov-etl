"""
Load DfE "Special educational needs in England" school-level data into the lake: for every school in England
(state-funded, independent, non-maintained special, PRUs), each January census from 2011 to 2026: pupils with SEN
support (School Action / School Action Plus before 2015), with a statement or EHC plan, by primary type of need, and
the school's SEN provision types and units.

Sources (one school-level file per census, January <year>):
    gov.uk "Special educational needs in England: January <year>", the underlying data ZIP (SFR school-level CSV),
        2011-2019. (January 2010 has no school-level file.)
    Explore Education Statistics "Special educational needs in England", releases 2019-20 to 2025-26 (January
        2020-2026): the school-level underlying data CSV each release publishes as a supporting file, read through
        the EES content API. (The 2025-26 release also has a new long "2026 format" school file; the supporting
        file keeps the earlier format, and its URNs are intact, so that is what is loaded.)

Column names change between years; each published name is mapped to one field name here (FIELDS / CONTEXT), and an
unknown column fails the load. Primary-need categories are kept as published (BESD before 2015 is not mapped to
SEMH from 2015, and so on).

Tables:
    s3://dantelore.data.incoming/dfe_sen_schools_files/release=<release>/<file>   source files, byte for byte
    incoming.dfe_sen_schools_values   long: one row per school x census x published column, values as published,
                                      with the field name it maps to; partitioned by release
    lake.dfe_sen_schools              one row per school x census year (lake_dfe_sen_schools.sql)

Usage:
    python dfe_sen_schools/dfe_sen_schools_load.py
    python dfe_sen_schools/dfe_sen_schools_load.py --lake-only
    python dfe_sen_schools/dfe_sen_schools_load.py --checks-only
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
TABLE = "dfe_sen_schools_values"
FILES_PREFIX = "dfe_sen_schools_files"
CONTENT_API = "https://content.explore-education-statistics.service.gov.uk/api"
PUBLICATION = "special-educational-needs-in-england"
GOVUK_API = "https://www.gov.uk/api/content/government/statistics/special-educational-needs-in-england-january-"
GOVUK_YEARS = range(2011, 2020)
USER_AGENT = {"User-Agent": "gov-etl data loader"}
SQL_DIR = Path(__file__).parent
CODES = {"x", ".", "..", "c", "z", "u", "low", ":", "NULL"}
NUMBER = re.compile(r"^(\d+(\.\d+)?|\d{1,3}(,\d{3})+)$")  # 2012 has thousands separators

NEEDS = {"spld", "mld", "sld", "pmld", "semh", "besd", "slcn", "hi", "vi", "msi", "pd", "asd", "oth", "nsa", "ds",
         "miss"}
PROV_2011 = {"autisticspecdis": "asd", "hearingimp": "hi", "modlearndif": "mld", "multisensimp": "msi",
             "other": "oth", "physdif": "pd", "profmultdif": "pmld", "severelearndif": "sld", "speclearndif": "spld",
             "visualimp": "vi"}


def norm(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


# normalised published name -> field (measures)
FIELDS = {"totalpupils": "total_pupils", "pupils": "total_pupils", "sensupport": "sen_support",
          "schoolaction": "school_action", "schoolactionplus": "school_action_plus",
          "nostatement": "sen_without_statement", "nostatements": "sen_without_statement",
          "statement": "statement_or_ehc_plan", "statements": "statement_or_ehc_plan",
          "statementehcplan": "statement_or_ehc_plan", "ehcplan": "statement_or_ehc_plan",
          "senunit": "sen_unit", "rpunit": "resourced_provision", "senunitpupils": "sen_unit_pupils",
          "rpunitpupils": "resourced_provision_pupils"}
for n in NEEDS:
    FIELDS[f"primaryneed{n}"] = f"primary_need_{n}"
    FIELDS[f"ehcprimaryneed{n}"] = f"ehc_primary_need_{n}"
    FIELDS[f"supprimaryneed{n}"] = f"sen_support_primary_need_{n}"
    FIELDS[f"prov{n}"] = f"provision_{n}"
for k, n in PROV_2011.items():
    FIELDS[f"prov{k}"] = f"provision_{n}"

# normalised published name -> field (school details and identifiers)
CONTEXT = {"urn": "urn", "laestab": "laestab", "estab": "estab", "schoolname": "school_name",
           "oldlacode": "old_la_code", "lacodeold": "old_la_code", "newlacode": "new_la_code",
           "lacodenew": "new_la_code", "laname": "la_name", "region": "region_name", "regionname": "region_name",
           "regioncode": "region_code", "country": "country_name", "countryname": "country_name",
           "countrycode": "country_code", "phasetypegrouping": "phase_type_grouping",
           "typeofestablishment": "type_of_establishment", "typeofestablishmentname": "type_of_establishment",
           "schooltype": "school_type", "schooltypemain": "school_type_main", "form7schooltype": "form7_school_type",
           "form7schooltypedescription": "form7_school_type_description", "phaseofeducation": "phase_of_education",
           "sexofschooldescription": "sex_of_school", "gender": "sex_of_school", "denomination": "denomination",
           "admissionspolicy": "admissions_policy", "admission": "admissions_policy", "opendate": "open_date",
           "wardcode": "ward_code", "wardname": "ward_name", "parlconcode": "pcon_code", "parlyconcode": "pcon_code",
           "parlccode": "pcon_code", "pconcode": "pcon_code", "parlconname": "pcon_name",
           "parlyconname": "pcon_name", "parlcname": "pcon_name", "pconname": "pcon_name",
           "districtadministrativecode": "district_code", "districtadministrativename": "district_name",
           "urbanrural": "urban_rural", "lsoa11": "lsoa11", "schoolpostcode": "postcode",
           "middleschool": "middle_school", "allthrough": "all_through", "hospitalschool": "hospital_school",
           "generalhospitalschool": "hospital_school", "timeperiod": "time_period",
           "timeidentifier": "time_identifier", "geographiclevel": "geographic_level", "year": "year",
           "level": "level", "term": "term"}

SCHEMA = pa.schema([("census_year", pa.int32()), ("source_file", pa.string()), ("source_row", pa.int32()),
                    ("urn", pa.string()), ("laestab", pa.string()), ("published_field", pa.string()),
                    ("field", pa.string()), ("value", pa.string())])


def get(url, **kwargs):
    for attempt in range(6):
        r = requests.get(url, headers=USER_AGENT, timeout=600, **kwargs)
        if r.status_code not in (429, 500, 502, 503, 504):
            r.raise_for_status()
            return r
        time.sleep(10 * (attempt + 1))
    r.raise_for_status()


def decode(raw):
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def parse(release, census_year, name, raw):
    rows = list(csv.reader(io.StringIO(decode(raw))))
    header = [h.strip() for h in rows[0]]
    fields = []
    for i, h in enumerate(header):
        n = norm(h)
        # 2026 has two unnamed columns at the end (blank except in one row); kept, unmapped, as unnamed_<n>
        f = FIELDS.get(n) or CONTEXT.get(n) or (f"unnamed_{i + 1}" if h == "" else None)
        if f is None:
            raise ValueError(f"{release}: unknown column {h!r}")
        fields.append(f)
    if len(set(fields)) != len(fields):
        raise ValueError(f"{release}: two columns map to one field: {sorted({f for f in fields if fields.count(f) > 1})}")
    idx = {f: i for i, f in enumerate(fields)}
    cols = {k: [] for k in SCHEMA.names}
    problems, seen, n_rows = [], set(), 0
    for n, r in enumerate(rows[1:], 2):
        if not any(c.strip() for c in r):
            continue
        r = [c.strip() for c in r]
        if any(r[len(header):]) or len(r) < len(header):
            problems.append(f"row {n}: {len(r)} cells, header has {len(header)}")
            continue
        if "geographic_level" in idx and r[idx["geographic_level"]] != "School":
            problems.append(f"row {n}: geographic level {r[idx['geographic_level']]!r}")
        urn = r[idx["urn"]]
        if not re.fullmatch(r"\d{5,7}", urn):
            problems.append(f"row {n}: URN {urn!r}")
        laestab = r[idx["laestab"]] if "laestab" in idx else r[idx["old_la_code"]] + r[idx["estab"]]
        if not re.fullmatch(r"\d{7}", laestab):
            problems.append(f"row {n}: LAESTAB {laestab!r}")
        if urn in seen:
            problems.append(f"row {n}: repeated URN {urn}")
        seen.add(urn)
        n_rows += 1
        for h, f, v in zip(header, fields, r):
            if f in FIELDS.values() and v != "" and not NUMBER.match(v) and v not in CODES \
                    and not (f.startswith("provision_") or f in ("sen_unit", "resourced_provision")):
                problems.append(f"row {n}: {h} = {v!r}")
            if v == "":
                continue
            cols["published_field"].append(h)
            cols["field"].append(f)
            cols["value"].append(v)
            cols["source_row"].append(n)
            cols["urn"].append(urn)
            cols["laestab"].append(laestab)
    if problems:
        raise ValueError(f"{release}: {len(problems)} problems, e.g. {problems[:10]}")
    size = len(cols["field"])
    cols["census_year"] = [census_year] * size
    cols["source_file"] = [name] * size
    print(f"  {release}: January {census_year}, {n_rows:,} schools, {len(header)} columns")
    return pa.table(cols, schema=SCHEMA)


def govuk_file(year):
    page = get(GOVUK_API + str(year)).json()
    atts = [a for a in page["details"].get("attachments", [])
            if re.search(r"underlying data", a.get("title", ""), re.I) and a.get("url", "").endswith(".zip")]
    if len(atts) != 1:
        raise ValueError(f"gov.uk {year}: {len(atts)} underlying data ZIPs")
    url = atts[0]["url"]
    raw = get(url).content
    z = zipfile.ZipFile(io.BytesIO(raw))
    csvs = [n for n in z.namelist() if n.lower().endswith(".csv")]
    if len(csvs) != 1:
        raise ValueError(f"gov.uk {year}: {csvs}")
    return url.rsplit("/", 1)[-1], raw, csvs[0], z.read(csvs[0])


def ees_files():
    r = get(f"{CONTENT_API}/publications/{PUBLICATION}/releases", params={"pageSize": 50}).json()
    out = []
    for item in (r["results"] if isinstance(r, dict) else r):
        slug = item["slug"]
        content = get(f"{CONTENT_API}/publications/{PUBLICATION}/releases/{slug}/data-content").json()
        files = [f for f in content["supportingFiles"]
                 if f["extension"] == "csv" and re.search(r"school", f["filename"], re.I)]
        if len(files) != 1:
            raise ValueError(f"EES {slug}: {[f['filename'] for f in files]}")
        out.append((slug, content["releaseVersionId"], files[0]))
    return sorted(out)


def upload(release, files, table, tmp):
    files_prefix = f"{FILES_PREFIX}/release={release}/"
    delete_folder_from_s3(S3_INCOMING_BUCKET, files_prefix)
    for name, raw in files:
        p = tmp / name
        p.write_bytes(raw)
        load_file_to_s3(str(p), S3_INCOMING_BUCKET, files_prefix + name)
    prefix = f"{TABLE}/release={release}/"
    delete_folder_from_s3(S3_INCOMING_BUCKET, prefix)
    out = tmp / f"{TABLE}_{release}.parquet"
    pq.write_table(table, out, compression="snappy")
    load_file_to_s3(str(out), S3_INCOMING_BUCKET, prefix + out.name)
    add_glue_partition("release", release, TABLE, "incoming", ATHENA_RESULTS_BUCKET)
    for p in tmp.iterdir():
        p.unlink()


def load():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for year in GOVUK_YEARS:
            zip_name, zip_raw, csv_name, csv_raw = govuk_file(year)
            release = f"govuk-{year}"
            upload(release, [(zip_name, zip_raw)], parse(release, year, csv_name, csv_raw), tmp)
        for slug, rv, f in ees_files():
            raw = get(f"{CONTENT_API}/releases/{rv}/files/{f['fileId']}").content
            release = f"ees-{slug}"
            year = int(slug[:4]) + 1
            upload(release, [(f["filename"], raw)], parse(release, year, f["filename"], raw), tmp)


# --- lake and checks ----------------------------------------------------------------------------------------------

def build_lake():
    print("Building lake.dfe_sen_schools")
    delete_folder_from_s3(S3_LAKE_BUCKET, "dfe_sen_schools/")
    run_athena_statement((SQL_DIR / "lake_dfe_sen_schools.sql").read_text(), "lake", ATHENA_RESULTS_BUCKET,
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
    per_year = q("""
        select census_year, count(*) as schools, count(distinct urn) as urns, sum(total_pupils) as pupils,
               sum(sen_support) as sen_support, sum(school_action) as school_action,
               sum(school_action_plus) as school_action_plus, sum(statement_or_ehc_plan) as statement_or_ehc,
               count_if(cardinality(suppression_codes) > 0) as rows_with_codes, max(release) as release
        from lake.dfe_sen_schools group by 1 order by 1""")
    print_rows("Schools and pupils per January census", per_year)
    inc = q(f"select census_year, count(distinct urn) as urns from incoming.{TABLE} group by 1 order by 1")
    if [(r["census_year"], r["urns"]) for r in inc] != [(r["census_year"], r["urns"]) for r in per_year]:
        failures.append("lake schools per year differ from incoming")
    dupes = q("select count(*) as n from (select census_year, urn from lake.dfe_sen_schools group by 1, 2 having count(*) > 1)")
    print_rows("Duplicate (census year, URN)", dupes)
    if dupes[0]["n"] != "0":
        failures.append("duplicate census year x URN")
    print_rows("Codes in the count columns (null in the lake, code kept in suppression_codes)", q("""
        select census_year, v as code, count(*) as cells
        from lake.dfe_sen_schools cross join unnest(map_values(suppression_codes)) as t(v)
        group by 1, 2 order by 1, 2"""))
    zero = q("""select count(*) as n from lake.dfe_sen_schools cross join unnest(suppression_codes) as t(k, v)
                where (k = 'sen_support' and sen_support is not null) or (k = 'statement_or_ehc_plan' and statement_or_ehc_plan is not null)
                   or (k = 'total_pupils' and total_pupils is not null)""")
    if zero[0]["n"] != "0":
        failures.append("a suppressed value has a number")
    print_rows("Primary need counts summed vs SEN support + statement/EHC (rows with no codes)", q("""
        select census_year, count(*) as schools,
               sum(reduce(map_values(primary_need), 0, (s, x) -> s + x, s -> s)) as primary_need_sum,
               sum(reduce(map_values(ehc_primary_need), 0, (s, x) -> s + x, s -> s)) as ehc_need_sum,
               sum(reduce(map_values(sen_support_primary_need), 0, (s, x) -> s + x, s -> s)) as support_need_sum,
               sum(coalesce(sen_support, school_action_plus)) as support_or_sap, sum(statement_or_ehc_plan) as ehc
        from lake.dfe_sen_schools where cardinality(suppression_codes) = 0 group by 1 order by 1"""))
    for table in ("dfe_school_census", "gias_establishments"):
        print_rows(f"SEN URNs not in lake.{table} (latest census year)", q(f"""
            select s.census_year, count(*) as urns, count_if(t.urn is null) as not_found
            from lake.dfe_sen_schools s left join (select distinct urn from lake.{table}) t on t.urn = s.urn
            where s.census_year = (select max(census_year) from lake.dfe_sen_schools) group by 1"""))
    print_rows("West Berkshire (869) state-funded schools", q("""
        select census_year, count(*) as schools, sum(total_pupils) as pupils, sum(sen_support) as sen_support,
               sum(school_action + school_action_plus) as school_action_all, sum(statement_or_ehc_plan) as statement_or_ehc
        from lake.dfe_sen_schools where old_la_code = '869' and phase_type_grouping like 'State-funded%'
        group by 1 order by 1"""))
    print_rows("Thatcham primary schools, January 2026", q("""
        select s.urn, s.school_name, s.total_pupils, s.sen_support, s.pct_sen_support, s.statement_or_ehc_plan,
               s.pct_statement_or_ehc_plan
        from lake.dfe_sen_schools s join lake.gias_establishments e on e.urn = s.urn
        where s.census_year = 2026 and e.la_code = '869' and e.town = 'Thatcham' order by 2"""))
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
