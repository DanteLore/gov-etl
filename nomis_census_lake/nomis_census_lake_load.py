"""
Build the Census 2021 lake tables from what the nomis_census_* and ons_*_lookup loaders put in `incoming`:

    lake.census_areas                  one row per area, with its local authority, region and town
    lake.nomis_census_commute_flows    home to workplace flows, both ends named, with same-area flags
    lake.nomis_census_occupation       } one row per area: the published counts plus local authority and town
    lake.nomis_census_industry         } (occupation and industry by ward only)
    lake.nomis_census_travel_method    }
    lake.nomis_census_travel_distance  }
    lake.nomis_census_car_availability }

Each build deletes the table's lake folder, rebuilds it with an Athena INSERT, then runs the quality checks.
Census 2021 is a snapshot, so this only needs rerunning if an incoming table or the SQL changes.

Usage:
    python nomis_census_lake/nomis_census_lake_load.py
    python nomis_census_lake/nomis_census_lake_load.py --checks-only
"""

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from helpers.aws import delete_folder_from_s3, query_athena, run_athena_statement
from nomis_census_industry.nomis_census_industry_load import INDUSTRY_CODES
from nomis_census_occupation.nomis_census_occupation_load import OCCUPATION_CODES
from nomis_census_travel.nomis_census_travel_load import TOPICS as TRAVEL_TOPICS

S3_LAKE_BUCKET = "dantelore.data.lake"
ATHENA_RESULTS_BUCKET = "dantelore.queryresults"
SQL_DIR = Path(__file__).parent

# table -> count columns, the total first
TOPICS = {
    "nomis_census_occupation": list(OCCUPATION_CODES.values()),
    "nomis_census_industry": list(INDUSTRY_CODES.values()),
    **{table: spec[3] for table, spec in TRAVEL_TOPICS.items()},
}
WARD_ONLY = ("nomis_census_occupation", "nomis_census_industry")
AREAS = {"oa": 188_880, "lsoa": 35_672, "msoa": 7_264, "ward": 7_638, "ltla": 331}


def topic_sql(table):
    ward_only = table in WARD_ONLY
    return (SQL_DIR / "lake_topic.sql").read_text().format(
        table=table, code="ward_cd" if ward_only else "geography_code",
        name="ward_nm" if ward_only else "geography_name",
        level="'ward'" if ward_only else "t.geography_level",
        columns=", ".join(f't."{c}"' for c in TOPICS[table]))


def build(table):
    sql = topic_sql(table) if table in TOPICS else (SQL_DIR / f"lake_{table}.sql").read_text()
    delete_folder_from_s3(S3_LAKE_BUCKET, f"{table}/")
    run_athena_statement(sql, "lake", ATHENA_RESULTS_BUCKET, wait_seconds=600)
    print(f"Built lake.{table}")


def q(sql):
    return query_athena(sql, "lake", ATHENA_RESULTS_BUCKET, wait_seconds=300)


def print_rows(title, rows):
    print(f"\n{title}")
    if not rows:
        print("  (none)")
        return
    widths = {k: max(len(k), *(len(str(r[k])) for r in rows)) for k in rows[0]}
    print("  " + "  ".join(k.rjust(w) for k, w in widths.items()))
    for r in rows:
        print("  " + "  ".join(str(r[k]).rjust(widths[k]) for k in widths))


def topic_check(table):
    """Counts per level equal incoming, column by column; one row per area; categories vs the total."""
    cols = TOPICS[table]
    sums = ", ".join(f'sum("{c}")' for c in cols)
    level = "'ward'" if table in WARD_ONLY else "geography_level"
    return q(f"""
        with l as (select geography_level, count(*) as n, count(distinct area_code) as areas, array[{sums}] as s,
                          count_if(la_code is null) as no_la, count_if(town_code is null) as no_town,
                          max(abs({' + '.join(f'"{c}"' for c in cols[1:])} - "{cols[0]}")) as max_gap
                   from lake.{table} group by 1),
             i as (select {level} as geography_level, count(*) as n, array[{sums}] as s from incoming.{table} group by 1)
        select '{table}' as table_name, coalesce(l.geography_level, i.geography_level) as level, l.n as lake_rows, l.areas,
               i.n as incoming_rows, l.s = i.s as sums_equal, l.s[1] as total, l.no_la, l.no_town, l.max_gap
        from i full join l on l.geography_level = i.geography_level order by 2""")


def quality_checks():
    failures = []
    queries = {
        "areas": """select geography_level, count(*) as n, count(distinct area_code) as areas,
                           count_if(la_code is null or la_name is null or region_name is null) as no_la,
                           count_if(town_code is not null) as with_town, count_if(town_share < 0.5) as town_under_half,
                           sum(residents_16_plus) as residents
                    from census_areas group by 1 order by 1""",
        "la_split": """select count(*) as n from (
                           select l.msoa21cd from incoming.ons_output_area_lookup_2021 l
                           join incoming.ons_census_area_lookup_2011_2021 c on c.geography_level = 'oa' and c.code_2021 = l.oa21cd
                           group by 1 having count(distinct c.lad22_code) > 1
                           union all
                           select oa21cd from incoming.ons_output_area_lookup_2021 l
                           join incoming.ons_census_area_lookup_2011_2021 c on c.geography_level = 'oa' and c.code_2021 = l.oa21cd
                           where c.lad22_code <> l.lad22cd)""",
        "flows": """with l as (select geography_level, count(*) as n, sum(people) as people, count_if(same_area) as same_rows,
                                      count_if(home_la_code is null) as no_home_la,
                                      count_if(workplace_la_code is null and workplace_country in ('England', 'Wales')) as no_work_la,
                                      count_if(place_of_work is null or same_area is null) as nulls
                               from nomis_census_commute_flows group by 1),
                         i as (select geography_level, count(*) as n, sum("count") as people from incoming.nomis_census_commute_flows group by 1)
                    select i.geography_level, i.n as incoming_rows, l.n as lake_rows, i.people as incoming_people,
                           l.people as lake_people, no_home_la, no_work_la, nulls
                    from i left join l on l.geography_level = i.geography_level order by 1""",
        "flow_dupes": """select count(*) as n from (select 1 from nomis_census_commute_flows
                         group by geography_level, home_code, workplace_code, place_of_work having count(*) > 1)""",
        "flow_same": """select geography_level, sum(if(in_employment, people)) as in_employment,
                               sum(if(same_area, people)) as same_area, sum(if(same_area and works_at_workplace, people)) as same_area_workplace,
                               sum(if(same_town, people)) as same_town, sum(if(same_local_authority, people)) as same_la
                        from nomis_census_commute_flows group by 1 order by 1""",
        "flow_vs_topic": """select f.geography_level, max(abs(f.p - t.total)) as max_gap, count(*) as areas,
                                   approx_percentile(abs(f.p - t.total), 0.5) as median_gap
                            from (select geography_level, home_code, sum(people) as p from nomis_census_commute_flows
                                  where in_employment group by 1, 2) f
                            join nomis_census_travel_method t on t.geography_level = f.geography_level and t.area_code = f.home_code
                            group by 1 order by 1""",
        "thatcham_areas": """select geography_level, count(*) as areas, sum(residents_16_plus) as residents, min(town_share) as min_share,
                                    array_join(array_agg(if(geography_level in ('msoa', 'ward'), area_name || ' ' || cast(town_share as varchar))), ', ') as names
                             from census_areas where town_name = 'Thatcham' group by 1 order by 1""",
        "thatcham_flows": """select geography_level, sum(if(in_employment, people)) as in_employment,
                                    sum(if(same_town, people)) as live_and_work, sum(if(same_town and works_at_workplace, people)) as at_a_workplace
                             from nomis_census_commute_flows where home_town_name = 'Thatcham' group by 1 order by 1""",
    }
    with ThreadPoolExecutor(6) as pool:
        futures = {k: pool.submit(q, sql) for k, sql in queries.items()}
        topics = list(pool.map(topic_check, TOPICS))
        r = {k: f.result() for k, f in futures.items()}

    print_rows("Areas per level", r["areas"])
    if {a["geography_level"]: int(a["n"]) for a in r["areas"]} != AREAS or any(
            a["n"] != a["areas"] or a["no_la"] != "0" for a in r["areas"]):
        failures.append("census_areas: unexpected areas, duplicates or areas without a local authority")
    print(f"\nMSOAs in two local authorities, or output areas whose authority differs between the ONS lookups: {r['la_split'][0]['n']}")
    if r["la_split"][0]["n"] != "0":
        failures.append("the ONS lookups disagree on local authority")

    print_rows("Flows, incoming vs lake", r["flows"])
    for f in r["flows"]:
        if (f["incoming_rows"], f["incoming_people"]) != (f["lake_rows"], f["lake_people"]):
            failures.append(f"flows {f['geography_level']}: lake differs from incoming")
        if any(f[k] != "0" for k in ("no_home_la", "no_work_la", "nulls")):
            failures.append(f"flows {f['geography_level']}: areas not matched or empty flags")
    print(f"\nDuplicate flows: {r['flow_dupes'][0]['n']}")
    if r["flow_dupes"][0]["n"] != "0":
        failures.append("duplicate flows")

    rows = [row for t in topics for row in t]
    print_rows("Topic tables, incoming vs lake (max_gap: categories summed vs the published total)", rows)
    for t in rows:
        if t["sums_equal"] != "true" or not t["lake_rows"] == t["areas"] == t["incoming_rows"]:
            failures.append(f"{t['table_name']} {t['level']}: lake differs from incoming")
        if t["no_la"] != "0":
            failures.append(f"{t['table_name']} {t['level']}: areas without a local authority")

    print_rows("People living and working in the same area, town, authority", r["flow_same"])
    print_rows("Residents in employment per area: flows vs travel method", r["flow_vs_topic"])
    print_rows("Areas whose town is Thatcham", r["thatcham_areas"])
    print_rows("Thatcham residents in employment", r["thatcham_flows"])

    if failures:
        raise SystemExit("\nFAILED: " + "; ".join(failures))
    print("\nHard checks passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checks-only", action="store_true", help="Run the quality checks on the tables as they are")
    args = parser.parse_args()
    if not args.checks_only:
        build("census_areas")  # the others join to it
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(build, ["nomis_census_commute_flows", *TOPICS]))
    quality_checks()


if __name__ == "__main__":
    main()
