# query_engine.py
import pandas as pd
import numpy as np
from scipy.stats import pearsonr

from data_sources import fetch_state_crop_data, fetch_district_crop_data, fetch_monthly_rainfall
from harmonize import canonical_state, canonical_crop
import config

def _ensure_year_col(df):
    # Try common names for year column
    for candidate in ["year", "season_year", "Season_Year"]:
        if candidate in df.columns:
            df["_year"] = pd.to_numeric(df[candidate], errors="coerce").astype("Int64")
            return df
    # fallback: try 'date' or 'timestamp'
    if "date" in df.columns:
        try:
            df["_year"] = pd.to_datetime(df["date"], errors="coerce").dt.year
            return df
        except Exception:
            pass
    df["_year"] = pd.NA
    return df

# 1) Top M crops in a state for a year range
def top_m_crops_by_state(state_name, year_start=None, year_end=None, M=5, force_refresh=False):
    state = canonical_state(state_name)
    df = fetch_state_crop_data(force_refresh=force_refresh)
    if df.empty:
        return {"error": "No crop state data loaded"}, []

    # Standardize column names
    if 'state' not in df.columns and 'State' in df.columns:
        df = df.rename(columns={'State':'state'})
    if 'crop' not in df.columns and 'Crop' in df.columns:
        df = df.rename(columns={'Crop':'crop'})
    if 'production' not in df.columns and 'Production' in df.columns:
        df = df.rename(columns={'Production':'production'})

    df = _ensure_year_col(df)
    df['state_norm'] = df['state'].apply(lambda x: canonical_state(str(x)))
    df['crop_norm'] = df['crop'].apply(lambda x: canonical_crop(str(x)))

    mask = df['state_norm'] == state
    if year_start:
        mask = mask & (df['_year'] >= int(year_start))
    if year_end:
        mask = mask & (df['_year'] <= int(year_end))

    sel = df.loc[mask, ['crop_norm', 'production']]
    if sel.empty:
        return {"error": "No data for state/year range"}, []

    agg = sel.groupby('crop_norm')['production'].sum(min_count=1).sort_values(ascending=False).head(M)
    result = agg.reset_index().rename(columns={'crop_norm':'crop', 'production':'total_production'}).to_dict(orient='records')

    provenance = {
        "dataset_title": "Crop - State level (data.gov.in)",
        "resource_id": config.CROP_STATE_RESOURCE_ID,
        "filters": {"state": state, "year_start": year_start, "year_end": year_end},
        "aggregation": f"sum(production) top {M}"
    }
    return result, [provenance]


# 2) Compare average annual rainfall between two states for last N years (if N omitted, use available overlap)
def compare_average_rainfall(state_a, state_b, N=None, year_start=None, year_end=None, force_refresh=False):
    df = fetch_monthly_rainfall(force_refresh=force_refresh)
    if df.empty:
        return {"error": "No rainfall data loaded"}, []

    # Standard column normalization
    # assume df has columns: 'state' or 'subdivision' or 'region', 'year', 'month', 'rain' or 'rainfall'
    if 'state' not in df.columns:
        # try to guess
        possibilities = [c for c in df.columns if c.lower() in ('state','subdivision','region')]
        if possibilities:
            df = df.rename(columns={possibilities[0]:'state'})

    if 'rainfall' not in df.columns and 'rain' in df.columns:
        df = df.rename(columns={'rain':'rainfall'})

    df = _ensure_year_col(df)
    df['state_norm'] = df['state'].astype(str).apply(lambda x: canonical_state(x))
    df['rainfall'] = pd.to_numeric(df.get('rainfall', df.get('rain','')), errors='coerce')

    sa = canonical_state(state_a)
    sb = canonical_state(state_b)

    df_sa = df[df['state_norm'] == sa]
    df_sb = df[df['state_norm'] == sb]

    if df_sa.empty or df_sb.empty:
        return {"error": "Data missing for one or both states"}, []

    # aggregate to annual rainfall for each state (sum monthly => annual), then average across years
    ann_sa = df_sa.groupby('_year')['rainfall'].sum(min_count=1).dropna()
    ann_sb = df_sb.groupby('_year')['rainfall'].sum(min_count=1).dropna()

    # determine overlapping years
    years = sorted(list(set(ann_sa.index.dropna().astype(int)) & set(ann_sb.index.dropna().astype(int))))
    if year_start:
        years = [y for y in years if y >= int(year_start)]
    if year_end:
        years = [y for y in years if y <= int(year_end)]
    if N:
        years = sorted(years)[-int(N):]

    if not years:
        return {"error": "No overlapping years found for requested range"}, []

    avg_sa = float(ann_sa.loc[years].mean())
    avg_sb = float(ann_sb.loc[years].mean())

    provenance = [
        {
            "dataset_title": "Monthly/Sub-divisional rainfall (data.gov.in / IMD source)",
            "resource_id": config.RAIN_MONTHLY_RESOURCE_ID,
            "filters": {"states": [sa, sb], "years": years},
            "aggregation": "sum(monthly rainfall) -> annual; then mean across years"
        }
    ]

    return {"state_a": sa, "state_b": sb, "years": years, "avg_annual_rainfall": {sa: avg_sa, sb: avg_sb}}, provenance


# 3) District with highest and lowest production of a crop in a state for a given (most recent) year
def district_extremes_for_crop(state_x, state_y, crop_z, year=None, force_refresh=False):
    df = fetch_district_crop_data(force_refresh=force_refresh)
    if df.empty:
        return {"error": "No district crop data loaded"}, []

    # normalize columns
    col_map = {}
    for c in df.columns:
        lc = c.lower()
        if 'district' in lc:
            col_map[c] = 'district'
        if 'state' in lc:
            col_map[c] = 'state'
        if 'crop' in lc:
            col_map[c] = 'crop'
        if 'production' in lc:
            col_map[c] = 'production'
        if 'year' in lc and 'season' not in lc:
            col_map[c] = 'year'
    if col_map:
        df = df.rename(columns=col_map)

    df = _ensure_year_col(df)
    df['state_norm'] = df['state'].apply(lambda x: canonical_state(str(x)))
    df['crop_norm'] = df['crop'].apply(lambda x: canonical_crop(str(x)))
    df['production'] = pd.to_numeric(df.get('production', pd.Series()), errors='coerce')

    # choose year: if not provided, pick most recent year with data
    if year is None:
        possible_years = df['_year'].dropna().unique()
        if len(possible_years) == 0:
            return {"error": "No year information in district dataset"}, []
        year = int(max(possible_years))

    sx = canonical_state(state_x)
    sy = canonical_state(state_y)
    cz = canonical_crop(crop_z)

    dfx = df[(df['state_norm'] == sx) & (df['crop_norm'] == cz) & (df['_year'] == year)]
    dfy = df[(df['state_norm'] == sy) & (df['crop_norm'] == cz) & (df['_year'] == year)]

    if dfx.empty or dfy.empty:
        return {"error": "No data for one of the states/crop/year combos"}, []

    # find max and min districts
    dfx_agg = dfx.groupby('district')['production'].sum(min_count=1).dropna()
    dfy_agg = dfy.groupby('district')['production'].sum(min_count=1).dropna()

    max_district = dfx_agg.idxmax()
    max_value = float(dfx_agg.max())
    min_district = dfy_agg.idxmin()
    min_value = float(dfy_agg.min())

    provenance = [
        {
            "dataset_title": "District Crop Production (data.gov.in)",
            "resource_id": config.CROP_DISTRICT_RESOURCE_ID,
            "filters": {"states": [sx, sy], "crop": cz, "year": year},
            "aggregation": "sum(production) grouped by district"
        }
    ]

    return {
        "year": year,
        "crop": cz,
        "state_x": sx,
        "state_y": sy,
        "state_x_max": {"district": max_district, "production": max_value},
        "state_y_min": {"district": min_district, "production": min_value}
    }, provenance


# 4) Production trend and correlation with rainfall for a region
def production_trend_and_correlation(state_name, crop_name, year_start=None, year_end=None, force_refresh=False):
    # Fetch datasets
    state_crop_df = fetch_state_crop_data(force_refresh=force_refresh)
    rain_df = fetch_monthly_rainfall(force_refresh=force_refresh)
    if state_crop_df.empty or rain_df.empty:
        return {"error": "Missing crop or rainfall data"}, []

    # normalize fields
    if 'state' not in state_crop_df.columns:
        # guess
        possible = [c for c in state_crop_df.columns if 'state' in c.lower()]
        if possible:
            state_crop_df = state_crop_df.rename(columns={possible[0]:'state'})
    if 'crop' not in state_crop_df.columns:
        possible = [c for c in state_crop_df.columns if 'crop' in c.lower()]
        if possible:
            state_crop_df = state_crop_df.rename(columns={possible[0]:'crop'})
    if 'production' not in state_crop_df.columns:
        possible = [c for c in state_crop_df.columns if 'production' in c.lower()]
        if possible:
            state_crop_df = state_crop_df.rename(columns={possible[0]:'production'})

    state_crop_df = _ensure_year_col(state_crop_df)
    state_crop_df['state_norm'] = state_crop_df['state'].apply(lambda x: canonical_state(str(x)))
    state_crop_df['crop_norm'] = state_crop_df['crop'].apply(lambda x: canonical_crop(str(x)))
    state_crop_df['production'] = pd.to_numeric(state_crop_df.get('production', 0), errors='coerce')

    rain_df = _ensure_year_col(rain_df)
    if 'state' not in rain_df.columns:
        possible = [c for c in rain_df.columns if c.lower() in ('state','subdivision','region')]
        if possible:
            rain_df = rain_df.rename(columns={possible[0]:'state'})
    rain_df['state_norm'] = rain_df['state'].apply(lambda x: canonical_state(str(x)))
    # assume monthly rainfall field named 'rainfall' or 'rain'
    if 'rainfall' not in rain_df.columns:
        if 'rain' in rain_df.columns:
            rain_df = rain_df.rename(columns={'rain':'rainfall'})
    rain_df['rainfall'] = pd.to_numeric(rain_df.get('rainfall', 0), errors='coerce')

    state = canonical_state(state_name)
    crop = canonical_crop(crop_name)

    # filter by state/crop/year range
    crop_sel = state_crop_df[(state_crop_df['state_norm'] == state) & (state_crop_df['crop_norm'] == crop)]
    rain_sel = rain_df[(rain_df['state_norm'] == state)]

    if year_start:
        crop_sel = crop_sel[crop_sel['_year'] >= int(year_start)]
        rain_sel = rain_sel[rain_sel['_year'] >= int(year_start)]
    if year_end:
        crop_sel = crop_sel[crop_sel['_year'] <= int(year_end)]
        rain_sel = rain_sel[rain_sel['_year'] <= int(year_end)]

    # aggregate crop to yearly production
    crop_yearly = crop_sel.groupby('_year')['production'].sum(min_count=1).dropna()
    # aggregate monthly rainfall to yearly totals
    rain_yearly = rain_sel.groupby('_year')['rainfall'].sum(min_count=1).dropna()

    common_years = sorted(list(set(crop_yearly.index.dropna().astype(int)) & set(rain_yearly.index.dropna().astype(int))))
    if not common_years:
        return {"error": "No overlapping years between crop and rainfall data"}, []

    crop_series = crop_yearly.loc[common_years].astype(float)
    rain_series = rain_yearly.loc[common_years].astype(float)

    # correlation (pearson) - handle short series safely
    corr = None
    pval = None
    try:
        if len(crop_series) >= 2:
            corr, pval = pearsonr(crop_series, rain_series)
            corr = float(corr)
            pval = float(pval)
    except Exception:
        corr = None
        pval = None

    # simple trend detection (slope from linear regression)
    x = np.arange(len(common_years))
    slope = None
    try:
        if len(x) >= 2:
            slope = np.polyfit(x, crop_series.values, 1)[0]
            slope = float(slope)
    except Exception:
        slope = None

    provenance = [
        {
            "dataset_title": "Crop state-level (data.gov.in)",
            "resource_id": config.CROP_STATE_RESOURCE_ID,
            "filters": {"state": state, "crop": crop, "years": common_years},
            "aggregation": "sum(production) per year"
        },
        {
            "dataset_title": "Monthly rainfall (data.gov.in / IMD)",
            "resource_id": config.RAIN_MONTHLY_RESOURCE_ID,
            "filters": {"state": state, "years": common_years},
            "aggregation": "sum(monthly) -> annual rainfall"
        }
    ]

    summary = {
        "state": state,
        "crop": crop,
        "years": common_years,
        "production_trend_slope": slope,
        "production_values": crop_series.to_dict(),
        "rainfall_values": rain_series.to_dict(),
        "pearson_correlation": corr,
        "pearson_pvalue": pval
    }

    return summary, provenance
