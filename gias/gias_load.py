"""
Load DfE Get Information About Schools (GIAS) into the lake: the full establishment extract (every establishment in
England and many beyond, open and closed) and the links extract (predecessor/successor/merger links between URNs),
one snapshot per load, plus a URN-to-school-lineage lookup.

Source:
    https://get-information-schools.service.gov.uk/Downloads, the public "all establishment data" CSVs:
        https://ea-edubase-api-prod.azurewebsites.net/edubase/downloads/public/edubasealldata<yyyymmdd>.csv
        https://ea-edubase-api-prod.azurewebsites.net/edubase/downloads/public/links_edubasealldata<yyyymmdd>.csv
    Daily snapshots; the loader takes today's (or the most recent of the last 7 days). Windows-1252 encoded.

Tables:
    s3://dantelore.data.incoming/gias_files/snapshot=<yyyy-mm-dd>/   the two CSVs, byte for byte
    incoming.gias_establishments     every column as published (strings, snake_case names), except the head
                                     teacher's title, first and last name, which are left out; partitioned by snapshot
    incoming.gias_links              the links extract as published, partitioned by snapshot
    lake.gias_establishments         one row per URN, latest snapshot, typed (lake_gias_establishments.sql)
    lake.gias_links                  one row per link, latest snapshot, typed (lake_gias_links.sql)
    lake.gias_school_lineage         one row per URN: the lineage it belongs to (built here from the latest links)

Lineage rule: a predecessor -> successor link carries a lineage on (both URNs get the same lineage_id) only when
    - it is a plain "Predecessor"/"Successor" link (not "- merged", "- amalgamated" or "- Split School"),
    - it is one-to-one: the predecessor has exactly one successor and the successor exactly one predecessor
      (counting every predecessor/successor link type, both directions de-duplicated), and
    - the predecessor has closed (or is open but proposed to close).
That covers academy conversion, re-brokering to another trust, fresh starts and other one-for-one replacements.
Mergers (several predecessors, or a merged/amalgamated link) and splits (several successors, or a split link,
including a school that stays open and spins off a new one) end the old lineages and start new ones; how each
lineage started and ended, and the URNs on the other side, are kept (lineage_started_from, lineage_ended_by,
*_urns_outside_lineage) so they can still be followed. GIAS sometimes records two URNs as each other's
predecessor; that pair is kept one way, from the URN that closed (earlier) to the other. Lineage id = the first URN
of the chain.

Usage:
    python gias/gias_load.py
    python gias/gias_load.py --lake-only
    python gias/gias_load.py --checks-only
"""
import argparse
import csv
import datetime
import io
import re
import sys
import tempfile
import time
from collections import defaultdict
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
BASE_URL = "https://ea-edubase-api-prod.azurewebsites.net/edubase/downloads/public/"
USER_AGENT = {"User-Agent": "gov-etl data loader"}
SQL_DIR = Path(__file__).parent
SQL_LAKE_TABLES = ["gias_establishments", "gias_links"]
LINEAGE_TABLE = "gias_school_lineage"

# The extract's header as published; a change fails the load so the Glue table can be updated deliberately.
PUBLISHED_COLUMNS = ['URN', 'LA (code)', 'LA (name)', 'EstablishmentNumber', 'EstablishmentName',
                     'TypeOfEstablishment (code)', 'TypeOfEstablishment (name)', 'EstablishmentTypeGroup (code)',
                     'EstablishmentTypeGroup (name)', 'EstablishmentStatus (code)', 'EstablishmentStatus (name)',
                     'ReasonEstablishmentOpened (code)', 'ReasonEstablishmentOpened (name)', 'OpenDate',
                     'ReasonEstablishmentClosed (code)', 'ReasonEstablishmentClosed (name)', 'CloseDate',
                     'PhaseOfEducation (code)', 'PhaseOfEducation (name)', 'StatutoryLowAge', 'StatutoryHighAge',
                     'Boarders (code)', 'Boarders (name)', 'NurseryProvision (name)', 'OfficialSixthForm (code)',
                     'OfficialSixthForm (name)', 'Gender (code)', 'Gender (name)', 'ReligiousCharacter (code)',
                     'ReligiousCharacter (name)', 'ReligiousEthos (name)', 'Diocese (code)', 'Diocese (name)',
                     'AdmissionsPolicy (code)', 'AdmissionsPolicy (name)', 'SchoolCapacity', 'SpecialClasses (code)',
                     'SpecialClasses (name)', 'CensusDate', 'NumberOfPupils', 'NumberOfBoys', 'NumberOfGirls',
                     'PercentageFSM', 'TrustSchoolFlag (code)', 'TrustSchoolFlag (name)', 'Trusts (code)',
                     'Trusts (name)', 'SchoolSponsorFlag (name)', 'SchoolSponsors (name)', 'FederationFlag (name)',
                     'Federations (code)', 'Federations (name)', 'UKPRN', 'FEHEIdentifier',
                     'FurtherEducationType (name)', 'LastChangedDate', 'Street', 'Locality', 'Address3', 'Town',
                     'County (name)', 'Postcode', 'SchoolWebsite', 'TelephoneNum', 'HeadTitle (name)',
                     'HeadFirstName', 'HeadLastName', 'HeadPreferredJobTitle', 'BSOInspectorateName (name)',
                     'InspectorateReport', 'DateOfLastInspectionVisit', 'NextInspectionVisit', 'TeenMoth (name)',
                     'TeenMothPlaces', 'CCF (name)', 'SENPRU (name)', 'EBD (name)', 'PlacesPRU', 'FTProv (name)',
                     'EdByOther (name)', 'Section41Approved (name)', 'SEN1 (name)', 'SEN2 (name)', 'SEN3 (name)',
                     'SEN4 (name)', 'SEN5 (name)', 'SEN6 (name)', 'SEN7 (name)', 'SEN8 (name)', 'SEN9 (name)',
                     'SEN10 (name)', 'SEN11 (name)', 'SEN12 (name)', 'SEN13 (name)',
                     'TypeOfResourcedProvision (name)', 'ResourcedProvisionOnRoll', 'ResourcedProvisionCapacity',
                     'SenUnitOnRoll', 'SenUnitCapacity', 'GOR (code)', 'GOR (name)', 'DistrictAdministrative (code)',
                     'DistrictAdministrative (name)', 'AdministrativeWard (code)', 'AdministrativeWard (name)',
                     'ParliamentaryConstituency (code)', 'ParliamentaryConstituency (name)', 'UrbanRural (code)',
                     'UrbanRural (name)', 'GSSLACode (name)', 'Easting', 'Northing', 'MSOA (name)', 'LSOA (name)',
                     'InspectorateName (name)', 'SENStat', 'SENNoStat', 'BoardingEstablishment (name)', 'PropsName',
                     'PreviousLA (code)', 'PreviousLA (name)', 'PreviousEstablishmentNumber', 'Country (name)',
                     'UPRN', 'SiteName', 'QABName (code)', 'QABName (name)', 'EstablishmentAccredited (code)',
                     'EstablishmentAccredited (name)', 'QABReport', 'CHNumber', 'MSOA (code)', 'LSOA (code)', 'FSM',
                     'AccreditationExpiryDate']
LEFT_OUT = {"HeadTitle (name)", "HeadFirstName", "HeadLastName"}  # personal data; still in the raw file
LINK_COLUMNS = {"URN": "urn", "LinkURN": "link_urn", "LinkName": "link_name", "LinkType": "link_type",
                "LinkEstablishedDate": "link_established_date"}
DATE = re.compile(r"^\d{2}-\d{2}-\d{4}$")


def snake(name):
    s = name.replace(" (code)", "_code").replace(" (name)", "_name")
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", s)
    s = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", "_", s)
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


COLUMNS = [(c, snake(c)) for c in PUBLISHED_COLUMNS if c not in LEFT_OUT]


def get(url):
    for attempt in range(5):
        r = requests.get(url, headers=USER_AGENT, timeout=600)
        if r.status_code not in (429, 500, 502, 503, 504):
            return r
        time.sleep(10 * (attempt + 1))
    return r


def download(tmp):
    """Today's snapshot, or the most recent of the last week."""
    today = datetime.date.today()
    for back in range(8):
        day = today - datetime.timedelta(days=back)
        stamp = day.strftime("%Y%m%d")
        est = get(f"{BASE_URL}edubasealldata{stamp}.csv")
        links = get(f"{BASE_URL}links_edubasealldata{stamp}.csv")
        if est.status_code == 200 and links.status_code == 200 and len(est.content) > 1_000_000:
            paths = []
            for name, r in ((f"edubasealldata{stamp}.csv", est), (f"links_edubasealldata{stamp}.csv", links)):
                p = tmp / name
                p.write_bytes(r.content)
                paths.append(p)
            print(f"Downloaded GIAS snapshot {day}: {len(est.content):,} + {len(links.content):,} bytes")
            return day.isoformat(), paths
    raise Exception("No GIAS snapshot found in the last week")


def read_csv(path):
    text = path.read_bytes().decode("cp1252")
    rows = list(csv.reader(io.StringIO(text)))
    header = rows[0]
    out = []
    for n, r in enumerate(rows[1:], 2):
        if not any(c.strip() for c in r):
            continue
        if len(r) != len(header):
            raise ValueError(f"{path.name} line {n}: {len(r)} fields, header has {len(header)}")
        out.append(r)
    return header, out


def parse_establishments(path, snapshot):
    header, rows = read_csv(path)
    if header != PUBLISHED_COLUMNS:
        added = [c for c in header if c not in PUBLISHED_COLUMNS]
        missing = [c for c in PUBLISHED_COLUMNS if c not in header]
        raise ValueError(f"GIAS header changed: added {added}, missing {missing}")
    idx = {c: i for i, c in enumerate(header)}
    urns = set()
    problems = []
    for n, r in enumerate(rows, 2):
        urn = r[idx["URN"]]
        if not re.fullmatch(r"\d{5,7}", urn):
            problems.append(f"line {n}: URN {urn!r}")
        if urn in urns:
            problems.append(f"line {n}: duplicate URN {urn}")
        urns.add(urn)
        for c in ("OpenDate", "CloseDate"):
            v = r[idx[c]]
            if v and not DATE.match(v):
                problems.append(f"line {n}: {c} {v!r}")
        for c in ("Easting", "Northing", "SchoolCapacity", "NumberOfPupils", "StatutoryLowAge", "StatutoryHighAge"):
            v = r[idx[c]]
            if v and not re.fullmatch(r"\d+(\.\d+)?", v):
                problems.append(f"line {n}: {c} {v!r}")
    if problems:
        raise ValueError(f"GIAS establishments: {len(problems)} problems, e.g. {problems[:10]}")
    data = {name: [r[idx[c]] for r in rows] for c, name in COLUMNS}
    data["source_row"] = list(range(2, len(rows) + 2))
    print(f"  establishments: {len(rows):,} rows")
    return pa.table({k: pa.array(v, pa.int32() if k == "source_row" else pa.string()) for k, v in data.items()})


def parse_links(path):
    header, rows = read_csv(path)
    if header != list(LINK_COLUMNS):
        raise ValueError(f"GIAS links header changed: {header}")
    problems = [f"line {n}: {r}" for n, r in enumerate(rows, 2)
                if not re.fullmatch(r"\d{5,7}", r[0]) or not re.fullmatch(r"\d{5,7}", r[1])
                or (r[4] and not DATE.match(r[4]))]
    if problems:
        raise ValueError(f"GIAS links: {len(problems)} problems, e.g. {problems[:10]}")
    data = {name: [r[i] for r in rows] for i, name in enumerate(LINK_COLUMNS.values())}
    data["source_row"] = list(range(2, len(rows) + 2))
    print(f"  links: {len(rows):,} rows")
    return pa.table({k: pa.array(v, pa.int32() if k == "source_row" else pa.string()) for k, v in data.items()})


def upload(snapshot, paths, tables, tmp):
    files_prefix = f"gias_files/snapshot={snapshot}/"
    delete_folder_from_s3(S3_INCOMING_BUCKET, files_prefix)
    for p in paths:
        load_file_to_s3(str(p), S3_INCOMING_BUCKET, files_prefix + p.name)
    for table, t in tables.items():
        prefix = f"{table}/snapshot={snapshot}/"
        delete_folder_from_s3(S3_INCOMING_BUCKET, prefix)
        out = tmp / f"{table}_{snapshot}.parquet"
        pq.write_table(t, out, compression="snappy")
        load_file_to_s3(str(out), S3_INCOMING_BUCKET, prefix + out.name)
        add_glue_partition("snapshot", snapshot, table, "incoming", ATHENA_RESULTS_BUCKET)


def load():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        snapshot, paths = download(tmp)
        tables = {"gias_establishments": parse_establishments(paths[0], snapshot),
                  "gias_links": parse_links(paths[1])}
        upload(snapshot, paths, tables, tmp)


# --- lineage ------------------------------------------------------------------------------------------------------

def link_kind(link_type):
    t = link_type.lower()
    if "split" in t:
        return "split"
    if "merged" in t:
        return "merged"
    if "amalgamated" in t:
        return "amalgamated"
    return "plain"


def lineage_rows(establishments, links):
    """establishments: {urn: (status, close date dd-mm-yyyy or '')}; links: rows of (urn, link_urn, link_type).

    GIAS sometimes records a pair of URNs as each other's predecessor. Such a pair is kept one way only: from the URN
    that closed (the earlier, if both did) to the other; if neither closed, the pair is dropped. Returns the lineage
    rows and the pairs resolved this way."""
    edges = {}  # (pred, succ) -> kinds
    for urn, link_urn, link_type in links:
        if link_type.startswith("Successor"):
            e = (urn, link_urn)
        elif link_type.startswith("Predecessor"):
            e = (link_urn, urn)
        else:
            continue
        if e[0] == e[1]:
            continue
        edges.setdefault(e, set()).add(link_kind(link_type))

    status = {u: v[0] for u, v in establishments.items()}

    def closed(u):
        d = establishments.get(u, ("", ""))[1]
        return (d[6:] + d[3:5] + d[:2]) if d else None

    resolved = []
    for a, b in [e for e in edges if e[0] < e[1] and (e[1], e[0]) in edges]:
        ca, cb = closed(a), closed(b)
        keep = (a, b) if ca and (not cb or ca <= cb) else (b, a) if cb else None
        for e in ((a, b), (b, a)):
            if e != keep:
                edges.pop(e)
        resolved.append((a, b, keep))
    succs, preds = defaultdict(set), defaultdict(set)
    for p, s in edges:
        succs[p].add(s)
        preds[s].add(p)
    next_in, prev_in = {}, {}
    for p, s in edges:
        if (len(succs[p]) == 1 and len(preds[s]) == 1 and edges[(p, s)] == {"plain"}
                and status.get(p) in ("Closed", "Open, but proposed to close")):
            next_in[p] = s
            prev_in[s] = p

    def how_started(u):
        if not preds[u]:
            return None
        kinds = set().union(*(edges[(p, u)] for p in preds[u]))
        if len(preds[u]) > 1 or kinds & {"merged", "amalgamated"}:
            return "merger"
        if "split" in kinds or any(len(succs[p]) > 1 for p in preds[u]):
            return "split"
        return "predecessor_still_open"

    def how_ended(u):
        if not succs[u]:
            return None
        kinds = set().union(*(edges[(u, s)] for s in succs[u]))
        if len(succs[u]) > 1 or "split" in kinds:
            return "split"
        if kinds & {"merged", "amalgamated"} or any(len(preds[s]) > 1 for s in succs[u]):
            return "merger"
        return "not_closed"

    nodes = set(establishments) | {u for e in edges for u in e}
    out = []
    for root in sorted(nodes, key=int):
        if root in prev_in:
            continue
        chain, seen = [root], {root}
        while chain[-1] in next_in:
            nxt = next_in[chain[-1]]
            if nxt in seen:
                break
            chain.append(nxt)
            seen.add(nxt)
        first, last = chain[0], chain[-1]
        started, ended = how_started(first), how_ended(last)
        for pos, urn in enumerate(chain):
            out.append({
                "urn": urn, "lineage_id": first, "lineage_position": pos, "lineage_length": len(chain),
                "lineage_first_urn": first, "lineage_latest_urn": last,
                "predecessor_urn": chain[pos - 1] if pos else None,
                "successor_urn": chain[pos + 1] if pos + 1 < len(chain) else None,
                "lineage_started_from": started, "lineage_ended_by": ended,
                "predecessor_urns_outside_lineage": sorted(preds[first], key=int) if pos == 0 else [],
                "successor_urns_outside_lineage": sorted(succs[last], key=int) if urn == last else [],
                "in_gias": urn in status,
            })
    covered = {r["urn"] for r in out}
    cyc = nodes - covered
    if cyc:
        # every URN on a pure cycle has a predecessor in the lineage graph, so no chain starts there
        raise ValueError(f"Lineage cycles among URNs {sorted(cyc, key=int)[:20]}")
    return out, resolved


def build_lineage(tmp):
    snap = q("select max(snapshot) as s from incoming.gias_establishments")[0]["s"]
    est = q(f"""select urn, establishment_status_name, close_date from incoming.gias_establishments
                where snapshot = '{snap}'""")
    lk = q(f"select urn, link_urn, link_type from incoming.gias_links where snapshot = '{snap}'")
    rows, resolved = lineage_rows({r["urn"]: (r["establishment_status_name"], r["close_date"]) for r in est},
                        [(r["urn"], r["link_urn"], r["link_type"]) for r in lk])
    schema = pa.schema([("urn", pa.string()), ("lineage_id", pa.string()), ("lineage_position", pa.int32()),
                        ("lineage_length", pa.int32()), ("lineage_first_urn", pa.string()),
                        ("lineage_latest_urn", pa.string()), ("predecessor_urn", pa.string()),
                        ("successor_urn", pa.string()),
                        ("lineage_started_from", pa.string()), ("lineage_ended_by", pa.string()),
                        ("predecessor_urns_outside_lineage", pa.list_(pa.string())),
                        ("successor_urns_outside_lineage", pa.list_(pa.string())), ("in_gias", pa.bool_()),
                        ("snapshot", pa.string())])
    for r in rows:
        r["snapshot"] = snap
    t = pa.Table.from_pylist(rows, schema=schema)
    out = tmp / f"{LINEAGE_TABLE}.parquet"
    pq.write_table(t, out, compression="snappy")
    delete_folder_from_s3(S3_LAKE_BUCKET, f"{LINEAGE_TABLE}/")
    load_file_to_s3(str(out), S3_LAKE_BUCKET, f"{LINEAGE_TABLE}/{out.name}")
    print(f"Built lake.{LINEAGE_TABLE}: {len(rows):,} URNs from snapshot {snap}")
    for a, b, keep in resolved:
        print(f"  URNs {a} and {b} are each recorded as the other's predecessor: kept {keep or 'neither'}")


def build_lake():
    for table in SQL_LAKE_TABLES:
        print(f"Building lake.{table}")
        delete_folder_from_s3(S3_LAKE_BUCKET, f"{table}/")
        run_athena_statement((SQL_DIR / f"lake_{table}.sql").read_text(), "lake", ATHENA_RESULTS_BUCKET,
                             wait_seconds=600)
    with tempfile.TemporaryDirectory() as tmp:
        build_lineage(Path(tmp))


# --- checks -------------------------------------------------------------------------------------------------------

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
        select (select count(*) from lake.gias_establishments) as lake_urns,
               (select count(distinct urn) from lake.gias_establishments) as distinct_urns,
               (select count(*) from incoming.gias_establishments
                 where snapshot = (select max(snapshot) from incoming.gias_establishments)) as incoming_rows,
               (select count(*) from lake.gias_links) as lake_links,
               (select count(*) from incoming.gias_links
                 where snapshot = (select max(snapshot) from incoming.gias_links)) as incoming_links,
               (select count(*) from lake.gias_school_lineage) as lineage_urns,
               (select count(distinct urn) from lake.gias_school_lineage) as lineage_distinct""")
    print_rows("Rows: lake vs latest incoming snapshot", counts)
    c = counts[0]
    if not (c["lake_urns"] == c["distinct_urns"] == c["incoming_rows"]):
        failures.append("lake.gias_establishments rows differ from incoming or URN not unique")
    if c["lake_links"] != c["incoming_links"]:
        failures.append("lake.gias_links rows differ from incoming")
    if c["lineage_urns"] != c["lineage_distinct"]:
        failures.append("lineage URN not unique")
    missing = q("""select count(*) as n from lake.gias_establishments e
                   left join lake.gias_school_lineage l on l.urn = e.urn where l.urn is null""")
    if missing[0]["n"] != "0":
        failures.append(f"{missing[0]['n']} establishments have no lineage row")

    print_rows("Establishments by status and type group", q("""
        select establishment_type_group, count(*) as urns, count_if(establishment_status like 'Open%') as open_,
               count_if(easting is not null) as with_coordinates
        from lake.gias_establishments group by 1 order by 2 desc"""))
    print_rows("Lineage: URNs per lineage and how lineages start and end", q("""
        select lineage_length, count(*) as urns, count(distinct lineage_id) as lineages,
               count_if(lineage_started_from = 'merger') as start_merger, count_if(lineage_started_from = 'split') as start_split,
               count_if(lineage_ended_by = 'merger') as end_merger, count_if(lineage_ended_by = 'split') as end_split
        from lake.gias_school_lineage group by 1 order by 1"""))
    print_rows("Lineages with more than one open URN (should be none)", q("""
        select l.lineage_id, count(*) as open_urns from lake.gias_school_lineage l
        join lake.gias_establishments e on e.urn = l.urn
        where e.establishment_status in ('Open', 'Open, but proposed to close')
        group by 1 having count(*) > 1 order by 2 desc limit 20"""))
    for table, key in (("dfe_school_applications_offers", "school_urn"), ("dfe_school_census", "urn"),
                       ("dfe_school_capacity", "urn")):
        print_rows(f"URNs in lake.{table} not in GIAS", q(f"""
            select count(distinct t.{key}) as urns, count(distinct if(e.urn is null, t.{key})) as not_in_gias
            from lake.{table} t left join lake.gias_establishments e on e.urn = t.{key}"""))
        print_rows(f"  examples", q(f"""
            select distinct t.{key} as urn from lake.{table} t
            left join lake.gias_establishments e on e.urn = t.{key}
            where e.urn is null and t.{key} is not null limit 10"""))
    print_rows("West Berkshire (869): establishments", q("""
        select establishment_type_group, establishment_status, count(*) as urns
        from lake.gias_establishments where la_code = '869' group by 1, 2 order by 1, 2"""))
    print_rows("West Berkshire: Thatcham schools and their lineages", q("""
        select e.urn, e.establishment_name, e.establishment_status, e.open_date, e.close_date, l.lineage_id,
               l.lineage_position, l.lineage_length
        from lake.gias_establishments e join lake.gias_school_lineage l on l.urn = e.urn
        where e.la_code = '869' and e.town = 'Thatcham'
          and e.establishment_type_group not in ('Independent schools', 'Other types')
        order by l.lineage_id, l.lineage_position"""))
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
