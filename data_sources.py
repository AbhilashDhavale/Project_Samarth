# data_sources.py
import os
import requests
import pandas as pd
from urllib.parse import urlencode
from pathlib import Path
import time

from config import API_KEY, CACHE_DIR, CROP_STATE_RESOURCE_ID, CROP_DISTRICT_RESOURCE_ID, RAIN_MONTHLY_RESOURCE_ID

Path(CACHE_DIR).mkdir(parents=True, exist_ok=True)

def _make_url(resource_id, params):
    base = f"https://api.data.gov.in/resource/{resource_id}"
    params = params.copy()
    params.update({"api-key": API_KEY, "format": "json"})
    return f"{base}?{urlencode(params)}"

def fetch_resource_to_df(resource_id, limit=10000, offset=0, filters=None, cache_name=None, force_refresh=False):
    """
    Fetch resource from data.gov.in and return a pandas DataFrame.
    Caches to CACHE_DIR/cache_name.parquet if cache_name provided.
    """
    if cache_name is None:
        cache_name = f"{resource_id}.parquet"
    cache_path = os.path.join(CACHE_DIR, cache_name)

    if os.path.exists(cache_path) and not force_refresh:
        try:
            df = pd.read_parquet(cache_path)
            return df
        except Exception:
            # Continue to re-fetch if cache read fails
            pass

    params = {"limit": limit, "offset": offset}
    if filters:
        params.update(filters)

    url = _make_url(resource_id, params)
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    payload = r.json()
    records = payload.get("records", [])
    df = pd.DataFrame(records)

    # Best-effort numeric conversion of important columns
    for col in ["production", "area", "year", "rainfall", "rainfall_mm", "annual"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Save parquet cache
    try:
        df.to_parquet(cache_path, index=False)
    except Exception as e:
        print("Warning: failed to write cache:", e)

    # Respect polite delay
    time.sleep(0.5)
    return df


# Convenience fetchers for your project (replace resource ids in config.py)
def fetch_state_crop_data(force_refresh=False):
    return fetch_resource_to_df(
        resource_id=CROP_STATE_RESOURCE_ID,
        limit=50000,
        cache_name="crop_state.parquet",
        force_refresh=force_refresh
    )


def fetch_district_crop_data(force_refresh=False):
    return fetch_resource_to_df(
        resource_id=CROP_DISTRICT_RESOURCE_ID,
        limit=200000,
        cache_name="crop_district.parquet",
        force_refresh=force_refresh
    )


def fetch_monthly_rainfall(force_refresh=False):
    return fetch_resource_to_df(
        resource_id=RAIN_MONTHLY_RESOURCE_ID,
        limit=200000,
        cache_name="rain_monthly.parquet",
        force_refresh=force_refresh
    )
