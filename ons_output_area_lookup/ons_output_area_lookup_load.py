"""
Load the ONS lookups from 2021 Census output areas to LSOAs, MSOAs, 2022 wards and 2024 built-up areas (towns)
into S3 as one table, one row per output area, so Census 2021 figures can be grouped into towns and wards.

Source: ONS Open Geography Portal, "Output Area (2021) to LSOA to MSOA to LAD (December 2021) Exact Fit",
"Output Area (2021) to WD to LAD to CTYUA to RGN to CTRY (2022) Best Fit" and "Output Area (2021) to BUA to LAD
to Region (April 2024) Best Fit" lookups. England and Wales, 188,880 output areas. Static: load once.

Usage:
    python ons_output_area_lookup/ons_output_area_lookup_load.py
"""

import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from helpers.aws import load_file_to_s3

S3_INCOMING_BUCKET = "dantelore.data.incoming"
TABLE = "ons_output_area_lookup_2021"
SERVICE = "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/{name}/FeatureServer/0/query"
PAGE = 1000
OUTPUT_AREAS = 188_880

# service -> source field: our column
LOOKUPS = {
    "OA_LSOA_MSOA_EW_DEC_2021_LU_v3": {
        "OA21CD": "oa21cd", "LSOA21CD": "lsoa21cd", "LSOA21NM": "lsoa21nm", "MSOA21CD": "msoa21cd",
        "MSOA21NM": "msoa21nm"},
    "OA21_WD22_LTLA22_UTLA22_RGN22_CTRY22_EW_LU_v2": {
        "OA21CD": "oa21cd", "WD22CD": "wd22cd", "WD22NM": "wd22nm", "LTLA22CD": "lad22cd", "LTLA22NM": "lad22nm",
        "RGN22CD": "rgn22cd", "RGN22NM": "rgn22nm"},
    "OA21_BUA24_LAD24_RGN24_EW_LUv1": {"OA21CD": "oa21cd", "BUA24CD": "bua24cd", "BUA24NM": "bua24nm"},
}


def fetch(service, fields):
    def page(offset):
        for attempt in range(4):
            try:
                r = requests.get(SERVICE.format(name=service), timeout=120, params={
                    "where": "1=1", "outFields": ",".join(fields), "returnGeometry": "false",
                    "orderByFields": "ObjectId", "resultOffset": offset, "resultRecordCount": PAGE, "f": "json"})
                r.raise_for_status()
                return [f["attributes"] for f in r.json()["features"]]
            except (requests.RequestException, KeyError):
                if attempt == 3:
                    raise

    with ThreadPoolExecutor(4) as pool:
        rows = [row for p in pool.map(page, range(0, OUTPUT_AREAS + PAGE, PAGE)) for row in p]
    df = pd.DataFrame(rows)[list(fields)].rename(columns=fields).astype("string")
    if len(df) != OUTPUT_AREAS or df.oa21cd.nunique() != OUTPUT_AREAS:
        raise ValueError(f"{service}: {len(df):,} rows, {df.oa21cd.nunique():,} output areas")
    print(f"  {service}: {len(df):,} output areas")
    return df


def load():
    df = None
    for service, fields in LOOKUPS.items():
        part = fetch(service, fields)
        df = part if df is None else df.merge(part, on="oa21cd", how="outer", validate="one_to_one")
    if len(df) != OUTPUT_AREAS or df[["msoa21cd", "wd22cd", "lad22cd"]].isna().any().any():
        raise ValueError("The three lookups don't cover the same output areas")
    print(f"  {df.bua24cd.notna().sum():,} output areas in {df.bua24cd.nunique():,} built-up areas")
    with tempfile.NamedTemporaryFile(suffix=".parquet") as tmp:
        df.sort_values("oa21cd").to_parquet(tmp.name, index=False)
        load_file_to_s3(tmp.name, S3_INCOMING_BUCKET, f"{TABLE}/{TABLE}.parquet")


if __name__ == "__main__":
    load()
