"""
Load DfE "Primary and secondary school applications and offers" into the lake: school level, England, both
phases, every admission year from 2014 (as published in the latest release).

Source: Explore Education Statistics (EES), publication primary-and-secondary-school-applications-and-offers.
The school-level CSV is a "supporting file" of each release, so it isn't in the EES public API; the loader uses
the EES content API to find the latest release and downloads the release ZIP, which holds:
    supporting-files/AppsandOffers_<year>_SchoolLevel<date>.csv   school level, 2014 to date
    data/AppsandOffers<year>_LA_<date>.csv                        LA of residence, regional and national

Tables:
    incoming.dfe_school_applications_offers   school-level CSV byte for byte, partitioned by release
    incoming.dfe_applications_offers_la       LA-level CSV byte for byte, partitioned by release
    lake.dfe_school_applications_offers       one row per school (LAESTAB) x phase x admission year, from the
                                              latest release; rebuilt in full from lake_*.sql

Then runs quality checks against the lake table and fails if a hard check fails.

Usage:
    python dfe_school_applications_offers/dfe_school_applications_offers_load.py               # latest release
    python dfe_school_applications_offers/dfe_school_applications_offers_load.py --release 2025-26
    python dfe_school_applications_offers/dfe_school_applications_offers_load.py --lake-only   # rebuild + checks
"""

import argparse
import csv
import io
import sys
import tempfile
import zipfile
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from helpers.aws import (load_file_to_s3, add_glue_partition, delete_folder_from_s3, run_athena_statement,
                         query_athena)

S3_INCOMING_BUCKET = "dantelore.data.incoming"
S3_LAKE_BUCKET = "dantelore.data.lake"
ATHENA_RESULTS_BUCKET = "dantelore.queryresults"
SCHOOL_TABLE = "dfe_school_applications_offers"
LA_TABLE = "dfe_applications_offers_la"
LAKE_SQL = Path(__file__).parent / "lake_dfe_school_applications_offers.sql"

CONTENT_API = "https://content.explore-education-statistics.service.gov.uk/api"
PUBLICATION = "primary-and-secondary-school-applications-and-offers"

# Column order of the published CSVs. The Glue tables map columns by position, so a change fails the load.
SCHOOL_COLUMNS = [
    "time_period", "time_identifier", "geographic_level", "country_code", "country_name", "region_code",
    "region_name", "old_la_code", "new_la_code", "la_name", "school_phase", "school_laestab", "no_of_preferences",
    "no_of_preferences_99", "school_name", "total_number_places_offered", "number_preferred_offers",
    "number_1st_preference_offers", "number_2nd_preference_offers", "number_3rd_preference_offers",
    "times_put_as_any_preferred_school", "times_put_as_1st_preference", "times_put_as_2nd_preference",
    "times_put_as_3rd_preference", "proportion_1stprefs_v_1stprefoffers", "proportion_1stprefs_v_totaloffers",
    "all_applications_from_another_LA", "offers_to_applicants_from_another_LA", "establishment_type",
    "denomination", "FSM_eligible_percent", "admissions_policy", "urban_rural", "allthrough_school",
    "ParliamentaryConstituency_code", "ParliamentaryConstituency_name", "school_urn", "entry_year",
]
LA_COLUMNS = [
    "time_period", "time_identifier", "geographic_level", "country_code", "country_name", "region_code",
    "region_name", "new_la_code", "old_la_code", "la_name", "school_phase", "nc_year_admission",
    "admission_numbers", "applications_received", "online_applications", "online_apps_percent",
    "no_of_preferences", "no_of_preferences_99", "first_preference_offers", "first_preference_offers_percent",
    "second_preference_offers", "second_preference_offers_percent", "third_preference_offers",
    "third_preference_offers_percent", "one_of_the_three_preference_offers",
    "one_of_the_three_preference_offers_percent", "preferred_school_offer", "preferred_school_offer_percent",
    "non_preferred_offer", "non_preferred_offer_percent", "no_offer", "no_offer_percent", "schools_in_la_offer",
    "schools_in_la_offer_percent", "schools_in_another_la_offer", "schools_in_another_la_offer_percent",
    "offers_to_nonapplicants",
]
# DfE conventions: c = suppressed (2014 only), x = not available, z = not applicable; the school-level file
# also uses n/a, null and NULL for missing values
KNOWN_CODES = {"c", "x", "z", "n/a", "null", "NULL"}
SCHOOL_NUMERIC = [
    "no_of_preferences", "no_of_preferences_99", "total_number_places_offered", "number_preferred_offers",
    "number_1st_preference_offers", "number_2nd_preference_offers", "number_3rd_preference_offers",
    "times_put_as_any_preferred_school", "times_put_as_1st_preference", "times_put_as_2nd_preference",
    "times_put_as_3rd_preference", "proportion_1stprefs_v_1stprefoffers", "proportion_1stprefs_v_totaloffers",
    "all_applications_from_another_LA", "offers_to_applicants_from_another_LA", "FSM_eligible_percent",
]


def latest_release_slug():
    releases = requests.get(f"{CONTENT_API}/publications/{PUBLICATION}/releases", timeout=60).json()
    return next(r["slug"] for r in releases if r.get("latestRelease"))


def download_release(slug):
    content = requests.get(f"{CONTENT_API}/publications/{PUBLICATION}/releases/{slug}/data-content", timeout=60)
    content.raise_for_status()
    version_id = content.json()["releaseVersionId"]
    print(f"Release {slug}: version {version_id}, downloading release ZIP")
    response = requests.get(f"{CONTENT_API}/releases/{version_id}/files", params={"fromPage": "ReleaseDownloads"},
                            timeout=600)
    response.raise_for_status()
    return zipfile.ZipFile(io.BytesIO(response.content))


def one_file(archive, folder, contains):
    names = [n for n in archive.namelist()
             if n.startswith(f"{folder}/") and contains.lower() in n.lower() and n.lower().endswith(".csv")]
    if len(names) != 1:
        raise Exception(f"Expected one {folder}/*{contains}*.csv in the release ZIP, found {names}")
    return names[0]


def check_source(name, raw, expected_columns, numeric_columns):
    """Fail fast on a changed layout or an unknown DfE code, before anything is uploaded."""
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    header, body = rows[0], rows[1:]
    if header != expected_columns:
        raise Exception(f"{name}: columns changed.\n  expected {expected_columns}\n  got      {header}")
    if any(len(r) != len(header) for r in body):
        raise Exception(f"{name}: ragged rows")
    codes = {}
    for col in numeric_columns:
        i = header.index(col)
        for r in body:
            v = r[i].strip()
            if v:
                try:
                    float(v)
                except ValueError:
                    codes.setdefault(col, set()).add(v)
    unknown = {c: v - KNOWN_CODES for c, v in codes.items() if v - KNOWN_CODES}
    if unknown:
        raise Exception(f"{name}: unknown codes in numeric columns: {unknown}")
    print(f"  {name}: {len(body):,} rows, columns as expected, codes {({c: sorted(v) for c, v in codes.items()})}")


def land(table, slug, name, raw):
    prefix = f"{table}/release={slug}/"
    # Replace this release's partition (DfE amends releases in place, sometimes under a new file name)
    delete_folder_from_s3(S3_INCOMING_BUCKET, prefix)
    with tempfile.NamedTemporaryFile(suffix=".csv") as tmp:
        tmp.write(raw)
        tmp.flush()
        load_file_to_s3(tmp.name, S3_INCOMING_BUCKET, prefix + Path(name).name)
    add_glue_partition("release", slug, table, "incoming", ATHENA_RESULTS_BUCKET)


def load_incoming(slug):
    archive = download_release(slug)
    school_name = one_file(archive, "supporting-files", "SchoolLevel")
    la_name = one_file(archive, "data", "_LA_")
    school_raw, la_raw = archive.read(school_name), archive.read(la_name)
    check_source(school_name, school_raw, SCHOOL_COLUMNS, SCHOOL_NUMERIC)
    check_source(la_name, la_raw, LA_COLUMNS, LA_COLUMNS[12:])  # from admission_numbers on
    land(SCHOOL_TABLE, slug, school_name, school_raw)
    land(LA_TABLE, slug, la_name, la_raw)


def build_lake():
    print(f"Building lake.{SCHOOL_TABLE}")
    delete_folder_from_s3(S3_LAKE_BUCKET, f"{SCHOOL_TABLE}/")
    run_athena_statement(LAKE_SQL.read_text(), "lake", ATHENA_RESULTS_BUCKET)


def q(sql):
    return query_athena(sql, "lake", ATHENA_RESULTS_BUCKET, wait_seconds=120)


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


LATEST_LA = f"(select * from incoming.{LA_TABLE} where release = (select max(release) from incoming.{LA_TABLE}))"


def quality_checks():
    failures = []

    counts = q(f"""
        select l.time_period, l.school_phase, l.rows_lake, i.rows_incoming
        from (select cast(time_period as varchar) as time_period, school_phase, count(*) as rows_lake
              from lake.{SCHOOL_TABLE} group by 1, 2) l
        full join (select time_period, school_phase, count(*) as rows_incoming
                   from incoming.{SCHOOL_TABLE}
                   where release = (select max(release) from incoming.{SCHOOL_TABLE}) group by 1, 2) i
          on l.time_period = i.time_period and l.school_phase = i.school_phase
        order by 2, 1""")
    print_rows("Rows per admission year and phase (lake vs incoming latest release)", counts)
    if any(r["rows_lake"] != r["rows_incoming"] for r in counts):
        failures.append("lake row counts differ from incoming")

    dupes = q(f"""select count(*) as n from (select time_period, school_phase, school_laestab
                  from lake.{SCHOOL_TABLE} group by 1, 2, 3 having count(*) > 1)""")[0]["n"]
    print(f"\nDuplicate school_laestab x phase x year keys: {dupes}")
    if dupes != "0":
        failures.append("duplicate keys")

    print_rows("Suppression / DfE codes in the lake (null value, code kept in suppression_codes)", q(f"""
        select k as column_name, v as code, count(*) as rows
        from lake.{SCHOOL_TABLE} cross join unnest(suppression_codes) as t(k, v)
        group by 1, 2 order by 1, 2"""))

    print_rows("Offer consistency, rows breaking each rule (warnings: reported, not fixed)", q(f"""
        select
            count_if(number_preferred_offers > total_number_places_offered) as preferred_gt_total_offers,
            count_if(number_1st_preference_offers + number_2nd_preference_offers + number_3rd_preference_offers
                     > number_preferred_offers) as top3_gt_preferred_offers,
            count_if(number_1st_preference_offers > times_put_as_1st_preference) as first_offers_gt_first_prefs,
            count_if(times_put_as_1st_preference + times_put_as_2nd_preference + times_put_as_3rd_preference
                     > times_put_as_any_preferred_school) as top3_prefs_gt_any_prefs,
            count_if(offers_to_applicants_from_another_la > total_number_places_offered) as other_la_gt_total_offers,
            count_if(school_urn is null and not is_pseudo_school) as missing_urn,
            count_if(is_pseudo_school) as pseudo_school_rows
        from lake.{SCHOOL_TABLE}"""))

    # PAN isn't in the school-level file; the LA-level file has admission places for each LA
    print_rows("Offers > admission places, by LA (school offers summed by school LA vs LA admission_numbers)", q(f"""
        select s.school_phase, count(*) as la_years, count_if(s.offers > try_cast(l.admission_numbers as integer))
               as la_years_offers_gt_places
        from (select time_period, school_phase, old_la_code, sum(total_number_places_offered) as offers
              from lake.{SCHOOL_TABLE} where not is_pseudo_school group by 1, 2, 3) s
        join {LATEST_LA} l
          on cast(s.time_period as varchar) = l.time_period and s.school_phase = l.school_phase
         and s.old_la_code = l.old_la_code and l.geographic_level = 'Local authority'
        group by 1 order by 1"""))

    # Offers made by an LA's schools = offers to its own residents in its schools + offers to other LAs' applicants
    recon_sql = f"""
        select s.school_phase, s.time_period, s.offers as school_offers,
               try_cast(l.schools_in_la_offer as integer) as la_offers_in_home_la,
               s.offers_to_other_la as school_offers_to_other_la,
               s.offers - try_cast(l.schools_in_la_offer as integer) - s.offers_to_other_la as difference,
               try_cast(l.admission_numbers as integer) as la_admission_places
        from (select time_period, school_phase, old_la_code, sum(total_number_places_offered) as offers,
                     sum(offers_to_applicants_from_another_la) as offers_to_other_la
              from lake.{SCHOOL_TABLE} group by 1, 2, 3) s
        join {LATEST_LA} l
          on cast(s.time_period as varchar) = l.time_period and s.school_phase = l.school_phase
         and s.old_la_code = l.old_la_code and l.geographic_level = 'Local authority'"""
    wb = q(recon_sql + " where s.old_la_code = '869' order by 1, 2")
    print_rows("West Berkshire (869): school-level offers reconciled to LA-level figures", wb)
    if any(r["difference"] != "0" for r in wb):
        print("  WARNING: West Berkshire school-level offers don't reconcile to the LA-level file")
    print_rows("All LAs: LA-years where that reconciliation is off", q(f"""
        select school_phase, count(*) as la_years, count_if(difference <> 0) as la_years_not_reconciled,
               max(abs(difference)) as max_abs_difference
        from ({recon_sql}) group by 1 order by 1"""))

    if failures:
        raise Exception(f"Quality checks failed: {failures}")
    print("\nHard checks passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", help="Release slug, e.g. 2026-27 (default: latest)")
    parser.add_argument("--lake-only", action="store_true", help="Rebuild the lake table and run checks only")
    args = parser.parse_args()

    if not args.lake_only:
        load_incoming(args.release or latest_release_slug())
    build_lake()
    quality_checks()


if __name__ == "__main__":
    main()
