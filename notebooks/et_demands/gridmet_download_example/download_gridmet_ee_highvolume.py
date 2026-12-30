# -*- coding: utf-8 -*-
"""
Download or append gridMET daily time series for many grid cells using the
Google Earth Engine (GEE) *high-volume* endpoint.

Drop-in alternative to download_gridmet_opendap_v2.py:
  * same input CSV (requires GRIDMET_ID, LAT, LON, ELEV_M)
  * same output file names  (gridmet_historical_<GRIDMET_ID>.csv)
  * same columns, column order, date format and float format ('%.10f')
  * appends missing dates to existing CSV files without modifying existing rows
    (or re-downloads and replaces overlapping dates when -u/--update-data is set)
  * same GRID_FILE_PATH column written back into the input CSV

Data source: GEE collection IDAHO_EPSCOR/GRIDMET.
NOTE: Minor differences have been observed between gridMET data hosted in
Google Earth Engine (IDAHO_EPSCOR/GRIDMET) and the Northwest Knowledge Network
(NKN) THREDDS/OPeNDAP server. Users should track which source/download location
is used and exercise caution when mixing or appending across the two sources.

Optional: This GEE workflow supports downloading both original gridMET
reference ET (etr_mm, eto_mm) and OpenET bias-corrected gridMET reference ET
from projects/openet/assets/reference_et/conus/gridmet/daily/v1, written as
extra columns etr_mm_bc and eto_mm_bc after etr_mm and eto_mm. Turn off with
--no-bias-corrected (recommended when matching the standard 16-column OWRD
ET Demands climate CSV schema). Users should specify which reference ET column
(etref_field) to use in their ET Demands .ini file and include or exclude
ET Demands' separate bias-correction ratio table as needed so bias correction
is not skipped or applied twice.

Why the high-volume endpoint: each station/year-chunk is a small, simple
getRegion() request, and we fire many of them in parallel. That is exactly
the workload the high-volume endpoint is designed for.

Requirements:
    pip install earthengine-api refet pandas   (all included in py311)
    earthengine authenticate                   (one time)
    A Google Cloud project registered for Earth Engine (--project)

Example:
    python download_gridmet_ee_highvolume.py \
        -i or_et_cells_pts_example.csv -o climate_data \
        -y 1979-2025 --project my-ee-project --workers 20 --no-bias-corrected
"""
import argparse
import datetime as dt
import logging
import os
import random
import sys
import threading
import time
import timeit
from concurrent.futures import ThreadPoolExecutor, as_completed

import ee
import pandas as pd
import refet

pd.options.display.float_format = '{:,.10f}'.format


def _refet_fn(name):
    """refet <0.5 uses _name, refet >=0.5 uses name; support both."""
    return getattr(refet.calcs, name, None) or getattr(refet.calcs, '_' + name)


wind_height_adjust = _refet_fn('wind_height_adjust')
air_pressure = _refet_fn('air_pressure')
actual_vapor_pressure = _refet_fn('actual_vapor_pressure')

HIGH_VOLUME_URL = 'https://earthengine-highvolume.googleapis.com'
GRIDMET_COLL_ID = 'IDAHO_EPSCOR/GRIDMET'

# GEE band name -> intermediate column name used by the OpenDAP script.
# (OpenDAP 'pet' == GEE 'eto' == grass reference ET.)
PARAMS = {
    'etr':  'etr_mm',
    'eto':  'eto_mm',
    'pr':   'prcp_mm',
    'sph':  'q_kgkg',
    'srad': 'srad_wm2',
    'vs':   'u10_ms',
    'tmmx': 'tmax_k',
    'tmmn': 'tmin_k',
    'th':   'wdir_deg',   # optional
    'vpd':  'vpd_kpa',    # optional
}
EXTRA_VARS_AVAILABLE = ['th', 'vpd']
DEFAULT_VARS = [v for v in PARAMS if v not in EXTRA_VARS_AVAILABLE]

OUTPUT_ORDER = ['date', 'year', 'month', 'day', 'centroid_lat',
                'centroid_lon', 'elev_m', 'u2_ms', 'tmin_c', 'tmax_c',
                'srad_wm2', 'ea_kpa', 'pair_kpa', 'prcp_mm', 'etr_mm',
                'eto_mm']

# OpenET bias-corrected gridMET reference ET (optional).
# Output columns are the band names with "_mm_bc" appended.
BC_COLL_ID = 'projects/openet/assets/reference_et/conus/gridmet/daily/v1'
BC_BANDS = ['etr', 'eto']           # written as etr_mm_bc, eto_mm_bc


def bc_col_name(band):
    """Output column for a bias-corrected band, e.g. 'etr' -> 'etr_mm_bc'."""
    return '{}_mm_bc'.format(band.lower())


# gridMET grid definition (identical to the OpenDAP script)
GRIDMET_LON = -124.78749996666667
GRIDMET_LAT = 25.04583333333334
GRIDMET_CS = 0.041666666666666664


# --------------------------------------------------------------------------
# Earth Engine helpers
# --------------------------------------------------------------------------
def ee_initialize(project):
    """Initialize EE against the high-volume endpoint."""
    try:
        ee.Initialize(project=project, opt_url=HIGH_VOLUME_URL)
    except Exception:
        ee.Authenticate()
        ee.Initialize(project=project, opt_url=HIGH_VOLUME_URL)
    logging.info('Earth Engine initialized (high-volume endpoint), '
                 'project: {}'.format(project))


def _to_ee_projection(info):
    """Build an ee.Projection from projection().getInfo() (EPSG or WKT)."""
    crs = info.get('crs') or info.get('wkt')
    if crs is None or 'transform' not in info:
        raise RuntimeError('Unexpected projection info: {}'.format(info))
    return ee.Projection(crs, info['transform'])


def get_native_projection():
    """
    gridMET native projection (as an ee.Projection) so we sample exact
    gridMET pixels. GEE describes gridMET's CRS as WKT rather than an
    EPSG code, so handle either form.
    """
    info = ee.Image(ee.ImageCollection(GRIDMET_COLL_ID).first())\
        .select('tmmx').projection().getInfo()
    return _to_ee_projection(info), info


def get_bc_info(bc_bands):
    """
    Look up the OpenET bias-corrected collection once at start-up: check the
    requested bands exist, get its native projection, any scale factors,
    and the date range it covers.
    """
    coll = ee.ImageCollection(BC_COLL_ID)
    first = ee.Image(coll.first())
    info = ee.Dictionary({
        'bands': first.bandNames(),
        'props': first.toDictionary(),
        'proj': first.select(0).projection(),
        'tmin': coll.aggregate_min('system:time_start'),
        'tmax': coll.aggregate_max('system:time_start'),
    }).getInfo()

    available = info['bands']
    lookup = {b.lower(): b for b in available}
    missing = [b for b in bc_bands if b.lower() not in lookup]
    if missing:
        raise ValueError(
            'Bands {} not found in {}. Available bands: {}. Use --bc-bands '
            'to set them.'.format(missing, BC_COLL_ID, available))
    bands = {b: lookup[b.lower()] for b in bc_bands}   # out name -> band

    # apply scale factors if the asset stores scaled integers
    props = info['props']
    scales = {}
    for out_name, band in bands.items():
        sf = props.get('scale_factor_{}'.format(band),
                       props.get('scale_factor', 1))
        scales[out_name] = float(sf) if sf is not None else 1.0

    start = pd.to_datetime(info['tmin'], unit='ms', utc=True)
    end = pd.to_datetime(info['tmax'], unit='ms', utc=True)
    logging.info('Bias-corrected ET: {}\n  bands: {}  scale: {}\n  '
                 'available: {} to {}'.format(
                     BC_COLL_ID, bands, scales, start.date(), end.date()))
    return {'bands': bands, 'scales': scales,
            'proj': _to_ee_projection(info['proj']),
            'first_year': start.year, 'last_year': end.year}


def with_retries(func, *args, n_attempts=6, base_sleep=2, **kwargs):
    """Retry EE calls with exponential backoff (handles 429 / timeouts)."""
    for i in range(n_attempts):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            if i == n_attempts - 1:
                raise
            wait = base_sleep * 2 ** i + random.uniform(0, 1)
            logging.debug('  EE request failed ({}), retry {} in {:.1f}s'
                          .format(str(e)[:120], i + 1, wait))
            time.sleep(wait)


def ee_get_region(lon, lat, start, end, bands, proj,
                  coll_id=GRIDMET_COLL_ID):
    """
    One getRegion() call: daily values of `bands` at a single pixel of
    `coll_id` for [start, end). Returns a DataFrame with a 'date' column.
    """
    coll = ee.ImageCollection(coll_id).filterDate(start, end).select(bands)
    point = ee.Geometry.Point([lon, lat])
    rows = coll.getRegion(point, crs=proj).getInfo()
    if len(rows) <= 1:
        return pd.DataFrame(columns=['date'] + bands)
    df = pd.DataFrame(rows[1:], columns=rows[0])
    if coll_id == GRIDMET_COLL_ID:
        # gridMET image ids are YYYYMMDD; avoids any time-zone offsets
        df['date'] = pd.to_datetime(df['id'].astype(str), format='%Y%m%d')
    else:
        df['date'] = pd.to_datetime(df['time'], unit='ms', utc=True)\
            .dt.tz_localize(None).dt.normalize()
    return df[['date'] + bands]


def _year_chunks(years, chunk_years):
    """Yield (start, end) date strings covering `years` in chunks."""
    years = sorted(years)
    for y in range(years[0], years[-1] + 1, chunk_years):
        y_end = min(y + chunk_years - 1, years[-1])
        if any(y <= m <= y_end for m in years):
            # filterDate end is exclusive
            yield '{}-01-01'.format(y), '{}-01-01'.format(y_end + 1)


def fetch_bc(lon, lat, years, bc, chunk_years):
    """Download bias-corrected ET for `years`; columns date, <band>_mm_bc."""
    out_cols = [bc_col_name(b) for b in bc['bands']]
    band_names = list(bc['bands'].values())
    chunks = [with_retries(ee_get_region, lon, lat, s, e, band_names,
                           bc['proj'], BC_COLL_ID)
              for s, e in _year_chunks(years, chunk_years)]
    if not chunks:
        return pd.DataFrame(columns=['date'] + out_cols)
    df = pd.concat(chunks, ignore_index=True)
    for out_name, band in bc['bands'].items():
        df[bc_col_name(out_name)] = pd.to_numeric(
            df[band], errors='coerce') * bc['scales'][out_name]
    df = df.loc[df['date'].dt.year.isin(years)]
    df['date'] = df['date'].dt.strftime('%Y-%m-%d')
    return df[['date'] + out_cols].drop_duplicates('date', keep='last')


# --------------------------------------------------------------------------
# Per-station worker
# --------------------------------------------------------------------------
def process_station(row, out_folder, date_list, update_data, vars_to_dl,
                    output_order, proj, chunk_years, bc=None):
    """Download/append, post-process, and write one station. Returns (id, path)."""
    start_time = timeit.default_timer()
    gridmet_id = str(int(row.GRIDMET_ID))
    output_file = os.path.join(
        out_folder, 'gridmet_historical_{}.csv'.format(gridmet_id))
    bc_cols = [bc_col_name(b) for b in bc['bands']] if bc else []

    # ---- missing-date & append logic ----
    original_df = None
    existing_count = 0
    if os.path.isfile(output_file):
        logging.info('{}: file exists, checking for missing dates'
                     .format(gridmet_id))
        original_df = pd.read_csv(output_file)
        existing_dates = pd.to_datetime(original_df['date'])
        original_df['date'] = existing_dates.dt.strftime('%Y-%m-%d')
        existing_count = len(original_df)
        missing_dates = sorted(set(date_list) - set(existing_dates))
    else:
        logging.info('{}: creating new file'.format(gridmet_id))
        missing_dates = sorted(set(date_list))

    if update_data:
        # Re-download all requested years in date_list while keeping other
        # historical years already present in original_df
        years_to_fetch = sorted(set(date_list.year))
    else:
        # Append-only: fetch only years containing missing dates
        years_to_fetch = sorted(set(d.year for d in missing_dates))

    # ---- bias-corrected years needed ----
    # Years (within the collection's coverage) that are being downloaded
    # now, or that an existing file has no _mm_bc values for yet.
    bc_years = []
    if bc:
        bc_years = set(years_to_fetch)
        if original_df is not None:
            in_range = original_df.loc[pd.to_datetime(
                original_df['date']).isin(date_list)]
            yrs = pd.to_datetime(in_range['date']).dt.year
            if not all(c in in_range.columns for c in bc_cols):
                bc_years |= set(yrs)
            else:
                no_bc = in_range[bc_cols].isna().all(axis=1)
                bc_years |= set(yrs[no_bc])
        bc_years = sorted(y for y in bc_years
                          if bc['first_year'] <= y <= bc['last_year'])

    if not years_to_fetch and not bc_years:
        logging.info('{}: no missing dates, skipping'.format(gridmet_id))
        return gridmet_id, os.path.abspath(output_file)

    # ---- grid cell centroid (same formula as OpenDAP script) ----
    gridcell_lat = (int(abs(row.LAT - GRIDMET_LAT) / GRIDMET_CS) *
                    GRIDMET_CS + GRIDMET_LAT + 0.5 * GRIDMET_CS)
    gridcell_lon = (int(abs(row.LON - GRIDMET_LON) / GRIDMET_CS) *
                    GRIDMET_CS + GRIDMET_LON + 0.5 * GRIDMET_CS)

    export_df = None
    if years_to_fetch:
        # ---- gridMET EE requests, chunked by years ----
        chunks = [with_retries(ee_get_region, gridcell_lon, gridcell_lat,
                               s, e, vars_to_dl, proj)
                  for s, e in _year_chunks(years_to_fetch, chunk_years)]
        export_df = pd.concat(chunks, ignore_index=True)
        if export_df.empty:
            logging.warning('{}: no gridMET data returned'.format(gridmet_id))
            export_df = None

    if export_df is not None:
        export_df = export_df.rename(columns=PARAMS)
        for c in export_df.columns:
            if c != 'date':
                export_df[c] = pd.to_numeric(export_df[c], errors='coerce')

        # Restrict to the requested date_list window
        requested_dates = set(date_list.strftime('%Y-%m-%d'))
        export_df['year'] = export_df['date'].dt.year
        export_df['month'] = export_df['date'].dt.month
        export_df['day'] = export_df['date'].dt.day
        export_df['date'] = export_df['date'].dt.strftime('%Y-%m-%d')
        export_df = export_df.loc[
            export_df['date'].isin(requested_dates)].copy()

        # ---- post-processing (identical to OpenDAP script) ----
        export_df['prcp_mm'] = export_df['prcp_mm'].clip(lower=0)
        export_df['u2_ms'] = wind_height_adjust(export_df['u10_ms'], 10)
        export_df['elev_m'] = float(row.ELEV_M)
        export_df['centroid_lat'] = gridcell_lat
        export_df['centroid_lon'] = gridcell_lon
        export_df['pair_kpa'] = air_pressure(
            export_df['elev_m'], method='asce')
        export_df['ea_kpa'] = actual_vapor_pressure(
            export_df['q_kgkg'], export_df['pair_kpa'])
        export_df['tmax_c'] = export_df['tmax_k'] - 273.15
        export_df['tmin_c'] = export_df['tmin_k'] - 273.15

    if original_df is None and export_df is None:
        return gridmet_id, None

    # ---- merge / append with existing file ----
    # When update_data=False, keep='first' preserves every existing row in
    # original_df untouched and strictly appends only missing dates.
    # When update_data=True, keep='last' replaces overlapping dates with new data.
    frames = [df for df in (original_df, export_df) if df is not None and not df.empty]
    combined_df = pd.concat(frames, ignore_index=True, sort=True)
    for c in output_order:
        if c not in combined_df.columns:
            combined_df[c] = float('nan')

    dup_keep = 'last' if update_data else 'first'
    combined_df = combined_df[output_order].drop_duplicates('date', keep=dup_keep)

    # ---- add bias-corrected values (new values override old ones) ----
    if bc_years:
        bc_df = fetch_bc(gridcell_lon, gridcell_lat, bc_years, bc,
                         chunk_years).set_index('date')
        combined_df = combined_df.set_index('date')
        for c in bc_cols:
            if update_data:
                combined_df[c] = bc_df[c].reindex(combined_df.index)\
                    .combine_first(combined_df[c])
            else:
                combined_df[c] = combined_df[c].combine_first(
                    bc_df[c].reindex(combined_df.index))
        combined_df = combined_df.reset_index()

    combined_df = combined_df.dropna(how='all')
    for col in ('year', 'month', 'day'):
        combined_df[col] = combined_df[col].astype(int)
    combined_df = combined_df.sort_values(by=['year', 'month', 'day'])
    combined_df.to_csv(output_file, columns=output_order, index=False,
                       float_format='%.10f')

    elapsed = timeit.default_timer() - start_time
    added_rows = len(combined_df) - existing_count
    if original_df is None:
        action = 'created ({} rows)'.format(len(combined_df))
    elif update_data:
        action = 'updated ({} added, {} total rows)'.format(
            added_rows, len(combined_df))
    else:
        action = 'appended {} new row(s) ({} total rows)'.format(
            added_rows, len(combined_df))

    logging.info('{}: {} in {:.1f} s'.format(gridmet_id, action, elapsed))
    return gridmet_id, os.path.abspath(output_file)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main(input_csv, out_folder, project, year_filter='', update_data=False,
         optional_vars=None, workers=20, chunk_years=10,
         bias_corrected=True, bc_bands=None):

    os.makedirs(out_folder, exist_ok=True)
    input_df = pd.read_csv(input_csv)
    for col in ('GRIDMET_ID', 'LAT', 'LON', 'ELEV_M'):
        if col not in input_df.columns:
            raise ValueError('Input CSV is missing column: {}'.format(col))

    output_order = list(OUTPUT_ORDER)
    if bias_corrected:
        if isinstance(bc_bands, str):
            bc_bands = bc_bands.split(',')
        bc_bands = bc_bands or BC_BANDS
        output_order += [bc_col_name(b) for b in bc_bands]
    if optional_vars:
        if isinstance(optional_vars, str):
            optional_vars = optional_vars.split(',')
        if not set(optional_vars).issubset(EXTRA_VARS_AVAILABLE):
            raise ValueError('Optional vars must be in: {}'.format(
                ','.join(EXTRA_VARS_AVAILABLE)))
        output_order += [PARAMS[v] for v in optional_vars]
    else:
        optional_vars = []
    vars_to_dl = DEFAULT_VARS + list(optional_vars)

    # date list (clamped to yesterday so future dates are never requested)
    yesterday = pd.Timestamp(dt.date.today() - dt.timedelta(days=1))
    if year_filter:
        years = sorted(_parse_int_set(year_filter))
        req_start = pd.Timestamp('{}-01-01'.format(min(years)))
        req_end = min(pd.Timestamp('{}-12-31'.format(max(years))), yesterday)
        logging.info('\nDownloading Years: {}-{} ({} to {})'.format(
            min(years), max(years), req_start.date(), req_end.date()))
        date_list = pd.date_range(req_start, req_end)
    else:
        logging.info('\nDownloading full historical record (1979-present).')
        date_list = pd.date_range('1979-01-01', yesterday)

    ee_initialize(project)
    proj, proj_info = get_native_projection()
    logging.info('gridMET projection transform: {}'.format(
        proj_info['transform']))
    bc = get_bc_info(bc_bands) if bias_corrected else None

    if 'GRID_FILE_PATH' not in input_df.columns:
        input_df['GRID_FILE_PATH'] = None
    input_df['GRID_FILE_PATH'] = input_df['GRID_FILE_PATH'].astype(object)
    csv_lock = threading.Lock()
    n_total, n_done, failures = len(input_df), 0, []

    def save_input_csv():
        with csv_lock:
            input_df.to_csv(input_csv, index=False)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(process_station, row, out_folder, date_list,
                        update_data, vars_to_dl, output_order, proj,
                        chunk_years, bc): row.GRIDMET_ID
            for row in input_df.itertuples(index=False)
        }
        try:
            for fut in as_completed(futures):
                gid = futures[fut]
                n_done += 1
                try:
                    _, path = fut.result()
                    if path:
                        with csv_lock:
                            input_df.loc[input_df.GRIDMET_ID == gid,
                                         'GRID_FILE_PATH'] = path
                except Exception as e:
                    failures.append(gid)
                    logging.error('{}: FAILED - {}'.format(gid, e))
                if n_done % 25 == 0:
                    logging.info('Progress: {}/{}'.format(n_done, n_total))
                    save_input_csv()
        finally:
            save_input_csv()

    logging.info('\nFinished {} stations, {} failed.'.format(
        n_total, len(failures)))
    if failures:
        logging.info('Failed GRIDMET_IDs (re-run the script to retry): {}'
                     .format(', '.join(map(str, failures))))


def _parse_int_set(nputstr=''):
    """Return set of ints from a string like '1979-2025' or '2000,2002'."""
    selection = set()
    for tok in [x.strip() for x in nputstr.split(',')]:
        try:
            selection.add(int(tok))
        except ValueError:
            try:
                k = sorted(int(v.strip()) for v in tok.split('-'))
                if len(k) > 1:
                    selection.update(range(k[0], k[-1] + 1))
            except ValueError:
                pass
    return selection


def arg_parse():
    """Download or append gridMET point time series via the GEE high-volume endpoint."""
    p = argparse.ArgumentParser(
        description=arg_parse.__doc__,
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    p.add_argument('-i', '--input', required=True,
                   help='Input CSV with GRIDMET_ID, LAT, LON, ELEV_M')
    p.add_argument('-o', '--out-dir', required=True,
                   help='Output directory for gridMET time series CSVs')
    p.add_argument('-p', '--project', required=True,
                   help='Google Cloud project registered for Earth Engine')
    p.add_argument('-y', '--years', default=None, type=str,
                   help='Year(s) to download or append: YYYY or YYYY-YYYY')
    p.add_argument('-u', '--update-data', default=False,
                   action='store_true',
                   help='Re-download and overwrite existing dates within --years')
    p.add_argument('-ov', '--optional-vars', default=None, type=str,
                   help='Extra gridMET vars, comma separated (th,vpd)')
    p.add_argument('-w', '--workers', default=20, type=int,
                   help='Parallel EE requests (stations at once)')
    p.add_argument('-c', '--chunk-years', default=10, type=int,
                   help='Years per getRegion request')
    p.add_argument('-bc', '--bias-corrected', default=True,
                   action=argparse.BooleanOptionalAction,
                   help='Add OpenET bias-corrected reference ET columns '
                        '(etr_mm_bc, eto_mm_bc). Use --no-bias-corrected to skip')
    p.add_argument('--bc-bands', default=None, type=str,
                   help='Bands to read from the bias-corrected collection, '
                        'comma separated (default: etr,eto)')
    p.add_argument('--debug', default=logging.INFO, const=logging.DEBUG,
                   action='store_const', dest='loglevel',
                   help='Debug level logging')
    return p.parse_args()


if __name__ == '__main__':
    args = arg_parse()
    logging.basicConfig(level=args.loglevel, format='%(message)s')
    logging.getLogger('googleapiclient').setLevel(logging.ERROR)
    logging.info('\n{}'.format('#' * 80))
    logging.info('{0:<20s} {1}'.format('Run Time Stamp:',
                                       dt.datetime.now().isoformat(' ')))
    logging.info('{0:<20s} {1}'.format('Current Directory:', os.getcwd()))
    logging.info('{0:<20s} {1}'.format('Script:',
                                       os.path.basename(sys.argv[0])))
    main(input_csv=args.input, out_folder=args.out_dir,
         project=args.project, year_filter=args.years,
         update_data=args.update_data, optional_vars=args.optional_vars,
         workers=args.workers, chunk_years=args.chunk_years,
         bias_corrected=args.bias_corrected, bc_bands=args.bc_bands)
