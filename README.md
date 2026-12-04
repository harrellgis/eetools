# eetools

Reusable [Google Earth Engine](https://earthengine.google.com/) utilities for
satellite data processing and analysis. `eetools` wraps multi-sensor imagery
behind a consistent API: build cloud- and water-masked image collections, append
a harmonized set of spectral indices, reduce over time, export to Drive or Earth
Engine assets, and summarize/visualize the results. On top of the sensor builders
it provides temporal compositing, zonal statistics over site polygons, local
vector-file loading, and end-to-end site workflows.

Supported sources:

- **Optical and SAR:** Sentinel-2 SR, Landsat 5/7/8/9 C2 L2 SR, NASA HLS
  (L30/S30), Sentinel-1 SAR GRD.
- **MODIS:** MCD15A3H LAI/FPAR, MOD13Q1 NDVI/EVI, MCD43A4 NBAR (NDMI/NBR),
  MCD64A1 burned area, MOD17A3HGF NPP, MOD44B vegetation continuous fields.
- **Climate and water:** CHIRPS v3 precipitation (daily or pentad), TerraClimate,
  WorldClim V1 bioclim, OpenLandMap SM2RAIN precipitation climatology, NASA SMAP L4
  soil moisture, OPERA DSWx surface water, MERIT Hydro HAND.
- **Land cover and condition:** ESA WorldCover, Dynamic World, Hansen Global Forest
  Change, Meta/WRI 1 m canopy height, TNC Global Human Modification, BII
  (Biodiversity Intactness Index), Global Mangrove Watch,
  NASA Black Marble VIIRS (VNP46A2) nighttime lights, Google Satellite Embedding V1
  (AlphaEarth Foundations) annual 64-D embeddings.
- **Terrain, soil and ecology:** Copernicus DEM/terrain (incl. TPI), iSDA Africa soil
  carbon and texture, SoilGrids WRB reference soil groups, VECEA potential natural
  vegetation of eastern Africa, OpenLandMap PNV biomes, RESOLVE Ecoregions, WDPA
  protected-area vectors.

It also includes a **LandTrendr** temporal-segmentation method subpackage built on
the harmonized Landsat builders, and a `thresholding` module for adaptive
(edge-based Otsu) thresholds.

## Requirements

- Python ≥ 3.11
- A Google Earth Engine account, authenticated on the machine, and a registered
  Cloud project.

## Installation

This project is managed with [uv](https://docs.astral.sh/uv/).

```bash
# Clone, then create the environment and install (with dev dependencies)
uv sync
```

To use `eetools` as a dependency in another project, install it directly:

```bash
uv pip install -e /path/to/eetools      # editable
# or
uv pip install git+https://github.com/harrellgis/eetools.git
```

### Optional dependencies

Extra features live behind [optional extras](https://packaging.python.org/en/latest/specifications/dependency-specifiers/#extras) so the base install stays lean:

| Extra | Adds | For |
| --- | --- | --- |
| `notebook` | [`geemap`](https://geemap.org/) | Interactive Earth Engine map visualization in Jupyter notebooks |
| `local` | [`rasterio`](https://rasterio.readthedocs.io/), [`scipy`](https://scipy.org/) | Pixel area from local raster files with `eetools.local`; FCLS unmixing with `eetools.sma` |

```bash
# Local development — include an extra (or use --all-extras)
uv sync --extra notebook
uv sync --extra local

# As a dependency in another project
uv pip install -e "/path/to/eetools[notebook]"
# or
uv pip install "eetools[notebook] @ git+https://github.com/harrellgis/eetools.git"
```

## Authentication

Authenticate once per machine, then initialize in code with your project:

```bash
uv run earthengine authenticate
uv run earthengine set_project <your-project>   # optional: persists the default
```

```python
import eetools

eetools.initialize(project="your-project")   # registers the project + ee.Initialize()
```

`initialize()` stores the project via `eetools.configure()`; functions that need
it (e.g. asset exports) read it back through `eetools.get_project()`.

## Quickstart

```python
import ee
import eetools
from eetools.sensors.sentinel.preprocessing import get_s2_sr_collection
from eetools.io import export_image_to_drive

eetools.initialize(project="your-project")

aoi = ee.Geometry.Rectangle([39.20, -4.30, 39.25, -4.25])
start, end = ee.Date("2021-06-01"), ee.Date("2021-09-01")

# Cloud- and water-masked Sentinel-2 SR with spectral indices appended
collection = get_s2_sr_collection(aoi, start, end)

# Median composite, exported to Google Drive
composite = collection.select("NDVI").median().clip(aoi)
task = export_image_to_drive(
    image=composite,
    aoi=aoi,
    description="ndvi_median",
    folder="eetools_exports",
    file_prefix="ndvi_median",
    scale=10,
)
print(task.status())
```

Sentinel-2 pixels are cloud-masked with **Cloud Score+**
(`GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED`) by default. A pixel is kept where
`cs_cdf >= 0.60`. The score covers cloud, shadow, haze and thin cirrus, so there is no
separate shadow step. Use `cs_threshold` to tune it (0.50 to 0.65 is the usual range;
higher masks more) and `cs_band="cs"` to use the per-scene score. Pass
`cloud_mask="s2cloudless"` to get the s2cloudless probability plus dark-NIR shadow
projection, which was the default before 0.11.0. Use it to reproduce older composites:

```python
legacy = get_s2_sr_collection(aoi, start, end, cloud_mask="s2cloudless")
strict = get_s2_sr_collection(aoi, start, end, cs_threshold=0.65)
```

By default each collection carries a harmonized core of indices. To choose exactly
which indices each image gets, pass `indices` (by name) and/or `domains` (whole
families: `vegetation`, `water`, `moisture`, `soil`, `burn`, `urban`). Selection is
sensor-aware — red-edge indices (MTCI, IRECI, S2REP, BAIS2) compute on Sentinel-2 and
are silently skipped on sensors without a red edge.

```python
# Whole domains — here without water masking, since these families omit MNDWI.
veg_burn = get_s2_sr_collection(
    aoi, start, end, domains=["vegetation", "burn"], apply_water_masking=False
)

# Specific indices by name. Water masking is on by default, so the selection must
# include NDVI and MNDWI (both are read by the spectral water mask).
named = get_s2_sr_collection(
    aoi, start, end, indices=["NDVI", "MNDWI", "NDBI", "BAIS2"]
)
```

Indices come from a central registry (`eetools.sensors.indices.INDEX_REGISTRY`); the
same `indices`/`domains` arguments are accepted by `calc_indices()` directly. Adding a
new index is a single registry entry.

Use `eetools.compositing.build_period_composites` to reduce a collection to one composite per year or
month, or `build_seasonal_composites` to produce one composite per year restricted
to a recurring window of months (e.g. a wet or dry season):

```python
from eetools.compositing import build_seasonal_composites
from eetools.constants import SEASON_WET  # (3, 5) — Mar–May; override per region

# One median composite per year covering the wet-season months (Mar–May)
wet_season = build_seasonal_composites(
    collection=collection,
    bands=["NDVI"],
    start_year=2018,
    end_year=2023,
    season_months=SEASON_WET,
    season_name="wet",
    composite_stat="median",
)
# Each image carries year, season, season_months, image_count, composite_stat properties
```

`image_count` counts scenes. To document data gaps per pixel, pass
`add_clear_count=True` to `build_composite`, `build_period_composites` or
`build_seasonal_composites`. Each composite then gets a uint16 `clear_count` band: the
number of unmasked observations of the first requested band behind each pixel, so it
counts cloud-free valid observations when the collection is cloud-masked.

Every composite builder (`build_composite`, `build_period_composites`,
`build_seasonal_composites`, `build_period_stack`) also takes
`qa_layers=("clear_count", "doy", "gap")`, all opt-in:
- `"doy"` adds `obs_doy_median`, `obs_doy_min` and `obs_doy_max`: the median, earliest
  and latest day of the clear observations behind each pixel. Days are counted from
  1 January of the window's start year, so a window that crosses a year end continues
  past 365; `build_composite`, which has no window, uses the calendar day of year.
- `"gap"` adds `obs_gap_max`: the longest interval in days between consecutive clear
  observations, with the window's start and end as boundaries (FORCE's clear-sky gap
  statistic). It needs a window, so `build_composite` doesn't offer it.

Cost, from one profiled export (4 km × 4 km, 10 m, 25 Sentinel-2 scenes, B4 and B8; one
run per variant, so differences under ~20% are noise): `"doy"` cost nothing measurable
(13.0 EECU-s against a 15.7 EECU-s baseline), and `"gap"` added about a third (21.3 EECU-s).

These layers show whether a composite leans early or late in its window, or is "clear"
only at its ends, which a scene list cannot: cloud masking makes each pixel's usable
dates different. `collection_lineage(collection, periods, region=...)` lists the scenes in each
period (metadata only, one `getInfo`). Pass it to `export_composites_per_site(lineage=...)`
to record it in the manifests, where it is not hashed, so a changed scene set is visible
without forcing a re-export. For per-site scene tables, `zonal.export_scene_site_table`
takes `image_properties=S2_SCENE_PROPERTIES` (or `LANDSAT_SCENE_PROPERTIES`): scene cloud
cover, satellite, tile or path/row, and sun angle, as extra columns. The S2 and Landsat
builders keep those properties through processing.

```python
from eetools.compositing import build_period_stack, collection_lineage

periods = [("2021_dry", "2021-06-01", "2021-10-01"), ("2026_dry", "2026-06-01", "2026-10-01")]
stack = build_period_stack(col, ["B4", "B8"], periods, qa_layers=("clear_count", "doy", "gap"))
lineage = {sid: collection_lineage(col, periods, region=win) for sid, win in windows.items()}
```

Each sensor exposes a `get_<sensor>_collection(aoi, start_date, end_date, ...)`
builder (`get_l8_sr_collection`, `get_hls_merged_collection`,
`get_chirps_collection`, `get_modis_lai_fpar_col`, …) that validates the date
range, applies scale factors, and appends indices via the sensor's band map.
Static layers (`get_terrain`, `get_canopy_height`, `get_soil_carbon`,
`get_land_cover`, `get_bii`, …) take an optional AOI and return a single
`ee.Image`.

`woody_fraction_from_chm(chm=None, heights_m=(2, 3, 5), crs=..., crs_transform=...)`
(`eetools.sensors.canopy_height.preprocessing`) turns a fine canopy height model into
the fraction of each output pixel covered by canopy at or above each height. The
default CHM is the Meta 1 m one, and the output is 10 m by default. Bands:
`woody_frac_h2`, `woody_frac_h3`, `woody_frac_h5` (`h2p5` for 2.5 m), and
`chm_valid_frac`, the share of each pixel with valid CHM data. Values are float32 in
[0, 1]. It uses `reduceResolution` with `maxPixels=256`, because EE's default of 64 is
too small for 1 m to 10 m. Pass the same `crs_transform` you export with. The Meta CHM
is a fused 2009-2020 baseline, so never difference it against another epoch.

Fire and phenology:
- `get_firms(aoi, start, end, min_confidence=30)` (`eetools.sensors.firms.preprocessing`)
  returns daily FIRMS active-fire images with a 0/1 `fire` band.
- `firms_counts(regions, start_year, end_year, scale=1000)` counts fire pixel-days per
  region and year.
- `get_mcd12q2(aoi, start_year, end_year)` (`eetools.sensors.modis.preprocessing`)
  returns MODIS land-surface phenology with every date band as a day-of-year of the
  product year. Values <= 0 or > 365 are dates in the previous or next year.
- VIIRS continuity for when MODIS ends (`eetools.sensors.viirs.preprocessing`):
  `get_viirs_burned_area_collection` (VNP64A1, 500 m monthly) adds the same `burned`
  band as `get_modis_burned_area_collection`; `get_vnp22q2` (2013-2025) returns VNP22Q2
  dates under the MCD12Q2 names as day-of-year, with `NumCycles` derived and capped at 2.
  `get_firms` / `firms_counts` take `source="noaa20"` for NOAA-20 VIIRS 375 m active fire
  (from 2023-10-08, near-real-time; counts are not comparable with MODIS 1 km counts).

Biomass, radar and lidar:
- `get_esa_cci_agb(aoi, years=None)` returns ESA CCI Biomass v6 maps (bands `AGB`, `SD`,
  Mg/ha, 100 m) for 2007, 2010 and 2015-2022.
- `get_esa_cci_agb_change(aoi, start, end)` returns `agb_change` with the published
  `agb_change_sd` / `agb_change_qf`, for the published year pairs only.
- `get_palsar2_yearly(aoi, start_year, end_year)` returns PALSAR-2 HH/HV as gamma-naught
  dB, masked to land.
- `get_palsar2_scansar(aoi, start, end, polarizations=("HH", "HV"))` returns PALSAR-2
  ScanSAR L2.2 scenes as gamma-naught dB at 25 m (or linear power with `linear=True`).
  It keeps only scenes that have every requested polarisation, masks every pixel whose
  `MSK` class is not valid, and keeps `LIN` (local incidence angle in degrees). The
  record extends past the yearly mosaic's 2024 end.
- `palsar2_scansar_composite(collection, year, months=(6, 9))` reduces one season within
  one year. It averages in linear power and converts back to dB, and adds a
  `scene_count` band (the analogue of S2's `clear_count`) and a `lin_mean` band. Use the
  same months every year. ScanSAR reads about 1 dB away from the yearly mosaic, so
  don't mix the two in one series.
- `get_gedi_l4a_monthly` / `get_gedi_l2a_monthly` return quality-masked GEDI shots
  (`agbd`, `agbd_se` / `rh*`).
- `gedi_footprint_counts(collection, regions, start_year, end_year, scale=25)` counts
  valid shots per region and year.

Static canopy height baselines sit next to `get_canopy_height` (Meta 1 m) in
`eetools.sensors.canopy_height.preprocessing`:
- `get_eth_canopy_height_2020(aoi=None)` returns ETH 10 m bands `canopy_height` and
  `canopy_height_sd`, with no-data 255 masked.
- `get_glad_canopy_height_2019(aoi=None, pin_projection=False)` returns GLAD 30 m, with
  the water, snow and no-data codes masked.
- `get_glad_forest_height(aoi=None)` returns GLAD GLCLU2020 at ~30 m
  (Potapov et al. 2022, CC BY 4.0). Bands `canopy_height_2000` and
  `canopy_height_2020` are uint8 metres. Select `canopy_height_change` for
  signed int16 change in metres (2020 minus 2000, negative for loss). Zero is
  retained for below 3 m, non-forest and water, so changes to or from zero
  indicate crossing the 3 m mapping floor.
- `get_echosat(aoi=None, years=None, mask_water=True, pin_projection=False)` returns
  ECHOSAT annual canopy height for 2018-2024 at 10 m, as float metres, one
  `canopy_height_<year>` band per year. The source is int16 centimetres. ECHOSAT has
  no water mask of its own, so ESA WorldCover water is masked by default.
  `get_echosat_collection` returns the same data as one `canopy_height` image per
  year, for the time-series tools.

ETH, GLAD 2019 and Meta are single-epoch baselines, so never difference one product
against another. ECHOSAT is one consistent annual series, and GLAD GLCLU2020 maps 2000
and 2020 with one model, so differences within each are meaningful, but treat ECHOSAT
changes of a metre or two as noise.

`get_canopy_height(asset=...)` loads another canopy height image or collection in place
of Meta v1, for example a project's Meta/WRI CHMv2 clip. The first band becomes
`canopy_height`. To use it in the E6 baseline layer, pass the same ID to both calls so
the data register names the CHM you actually used:

```python
chm = "projects/my-project/assets/chmv2_site_clip"
layers = build_baseline_layers(region, chm_asset=chm)
register = baseline_layer_register(chm_asset=chm)  # version/licence from asset properties
woody = woody_fraction_from_chm(
    get_canopy_height(asset=chm, pin_projection=True), crs="EPSG:32737"
)
```

The asset is only used where you pass it. By default, calls still read Meta v1.

### Sites, zonal statistics, and workflows

Site boundaries are usually local files. `eetools.vectors` turns any format
geopandas can read (`.gpkg`, `.geojson`, `.shp`, …) into Earth Engine features with
`site_id` / `site_name` metadata:

```python
from eetools.vectors import vector_files_to_feature_collection

sites = vector_files_to_feature_collection([
    ("boundaries/site_a.gpkg", "A", "Site A"),
    ("boundaries/site_b.geojson", "B", "Site B"),
])
```

`eetools.zonal` reduces images and collections over those regions
(`reduce_image_over_region`, `image_collection_to_region_stats_fc`,
`image_collection_to_sample_fc`, `summarize_class_areas`,
`summarize_collection_histograms`) and returns flat `ee.FeatureCollection`s that
export cleanly as tables.
`annual_region_table(image_for_year, regions_fc, start_year, end_year, reducer=...,
scale=..., value_name=...)` builds the long per-year table (`region_id, year, value`)
from a function that returns one single-band image per year.

`eetools.workflows` chains these steps into one call:

```python
from functools import partial
from eetools.workflows import run_site_timeseries, run_baseline_assessment

# Annual median NDVI/EVI per site -> CSV in Drive
builder = partial(get_s2_sr_collection, indices=["NDVI", "MNDWI", "EVI"])
stats = run_site_timeseries(
    sites_fc=sites,
    collection_builder=builder,          # (aoi, start, end) -> ee.ImageCollection
    bands=["NDVI", "EVI"],
    start_date="2020-01-01",
    end_date="2024-01-01",
    export_folder="eetools_exports",
    file_prefix="s2_annual",
    scale=10,
)

# Static baseline: terrain, canopy height, land cover, soil carbon, BII,
# Hansen forest -> per-site summary CSV plus one GeoTIFF per layer
layers, summary = run_baseline_assessment(sites, export_folder="eetools_baseline")
```

Baseline layers come from `workflows.BASELINE_LAYER_REGISTRY`. Each entry has a
builder, a default export scale, a resampling method, and the dataset ID, version,
licence, unit and band. `baseline_layer_register()` returns those rows for a data
register. The registry holds the nine default layers plus the opt-in
`forest_lossyear`, `soilgrids_wrb` and `human_modification`.

`build_baseline_layers(region, layers=None, clip=False)` returns the layers
unclipped. `export_baseline_layers(..., dest="gcs", bucket=..., prefix=..., crs=...)`
writes one COG per layer over the study extent, on a snapped grid. A layer exported
coarser than its native resolution is aggregated first: mean for continuous layers,
mode for categorical ones. For example, canopy height goes from 1 m to 10 m by
mean, and is never exported at 1 m over a bbox.

```python
from eetools.workflows import build_baseline_layers, export_baseline_layers

names = ["dem", "canopy_height", "land_cover", "forest_lossyear", "human_modification"]
layers = build_baseline_layers(study_bbox, layers=names)
tasks = export_baseline_layers(
    layers, study_bbox, dest="gcs", bucket="my-bucket", prefix="proj/baseline",
    crs="EPSG:32737",
)
```

`run_seasonal_site_timeseries` does the same as `run_site_timeseries` with
seasonal composites. `scale` is required for all site timeseries functions: choose
the sensor's native resolution (e.g. 10 m for Sentinel-2, 30 m for HLS/Landsat).

`get_chirps_collection` takes `cadence="daily"` (default) or `"pentad"`. Pentad totals
over a year or more match the daily product at about 5x fewer image reads, so use
`"pentad"` for annual or multi-year sums and `"daily"` for short windows. For daily
data, `version="v2" | "v3_rnl" | "v3_sat"` picks the product (default: v3 `DAILY_RNL`).
`get_chirps_monthly_climatology(aoi)` gives 12 bands `m01`..`m12` (mean mm/month,
1991-2020), and `get_chirps_climatology(aoi)` the mean annual total.

`export_daily_rainfall_table` writes daily region means for one or more versions side
by side, with one CSV per version and year (`date, region_id, ppt_mm, chirps_version`).
Versions are never mixed in one table:

```python
from eetools.sensors.chirps.preprocessing import export_daily_rainfall_table

tasks = export_daily_rainfall_table(
    regions, "1991-01-01", "2026-01-01", id_property="site_id",
    versions=("v2", "v3_sat"), dest="gcs", bucket="my-bucket", prefix="proj/rainfall",
)
```

`export_scene_site_table` writes one row per scene x polygon, with no compositing:
`date, scene_id, region_id`, the mean of each band, `clear_frac` (valid pixels /
pixels inside the scene footprint) and `footprint_frac` (footprint pixels / polygon
pixels). Scenes that miss a polygon are dropped. Pass a masked collection with the
bands already added, for example NIRv for vegetation start of season. Build it with
`cloud_filter=None` so mostly cloudy tiles that are clear over a site are kept:

```python
from eetools.sensors.sentinel.preprocessing import get_s2_sr_collection
from eetools.zonal import export_scene_site_table

s2_with_nirv = get_s2_sr_collection(
    sites.geometry(), start, end, indices=["NIRv"], cloud_filter=None
)
task = export_scene_site_table(
    s2_with_nirv, sites, bands=["NIRv"], scale=10, dest="gcs",
    bucket="my-bucket", prefix="proj/scenes", name="nirv_scenes",
)
```

### Reference and degraded site selection

Site selection moved to tgbs_rs (`tgbs_rs.site_selection`) in eetools v0.17.0.

### Exports and uploads

`eetools.io` wraps `ee.batch.Export` for single images, image lists, whole
collections (`export_image_collection_to_drive`, with filenames taken from each
image's date), per-site collections, assets, and tables. `check_ee_task_status`
polls a task by ID. `upload_geotiff_to_asset` and `upload_shapefile_to_asset`
ingest local files as Earth Engine assets. They stage the files in a Cloud Storage
bucket you name, using the credentials Earth Engine already holds.

`export_image_to_gcs` and `export_table_to_gcs` export to a Cloud Storage bucket you
pass in. Images are written as cloud-optimised GeoTIFFs with a per-dtype no-data value
(-32768 int16, 0 uint8, 65535 uint16, -9999 float32), on a `scale` or, preferably, a
fixed `crs_transform` from `snapped_transform(region, crs, scale)` so every export of
a project shares one pixel grid. Task descriptions and object names are sanitised and
deterministic. With `skip_existing=True` (the default) an export whose file, or first
shard (`<prefix>-0000000000-0000000000.tif`), already exists is skipped and `None` is
returned. The check uses `google-cloud-storage`. Earth Engine writes
with the account that authenticated it, which needs `storage.objects.create` on the
bucket.

```python
from eetools.io import export_image_to_gcs, snapped_transform

transform = snapped_transform(window, "EPSG:32737", 10)
task = export_image_to_gcs(
    stack, window, bucket="my-bucket", file_name_prefix="proj/s2/site01_s2",
    crs="EPSG:32737", crs_transform=transform, dtype="int16",
)
```

`export_composites_per_site(image, windows_fc, product=..., bucket=..., prefix=...,
crs=..., scale=...)` exports one stack per window to
`<prefix>/<product>/<region_id>_<product>.tif` on the snapped grid, with a JSON band
manifest beside it. Read bands through the manifest, never by name or position:
- Band entries carry a 1-based `index`, `name`, `scale_factor`, `offset`, and every key
  you pass in `band_meta` (e.g. `metric`, `period_type`, `period`, `unit`, `source`).
- Decode with `physical = stored / scale_factor + offset`, after masking `nodata`
  (-32768 for int16 stacks).
- `crs_transform` is in EE / `rasterio.Affine` order.

Region ids and product names must match `[A-Za-z0-9_]+`. Re-running with the same
parameters skips finished exports. Different parameters raise an error unless you pass
`overwrite=True`.

### Texture

`eetools.sensors.texture` computes GLCM (Haralick) and first-order texture on any band,
typically a vegetation index on a same-season composite. Bands are quantized against a
fixed value range (`TEXTURE_VALUE_RANGES`, overridable per band), because `glcmTexture`
only accepts integers. Output bands are named `<band>_<metric>_r<radius>`.

```python
from eetools.sensors.texture import calc_texture

s2 = get_s2_sr_collection(aoi.buffer(1000), start, end, indices=["EVI"])  # buffer >= window half-width
evi = s2.select("EVI").median()

# Habitat-heterogeneity covariates: homogeneity + entropy at two ground windows
tex = calc_texture(evi, ["EVI"], window_m=[50, 250], scale_m=10, mask=habitat_mask)
# -> EVI_idm_r2, EVI_ent_r2, EVI_idm_r12, EVI_ent_r12

# Extra classification features
feats = stack.addBands(
    calc_texture(evi, ["EVI"], window_m=50, scale_m=10,
                 glcm_metrics=("idm", "contrast"), first_order=("sd",))
)
tex = tex.clip(aoi)  # clip AFTER texturing
```

The window is `radius` pixels of the *requested* scale, so export or sample at
`scale_m`. To view or sample at another scale, pass `pin_scale=True, crs=...`. This
reprojects the output so the window keeps its ground size, but costs about 55% more
compute. Texture within `radius` px of a masked area is computed from fewer pixels, so
treat it with care.

## Project layout

```
src/eetools/
├── __init__.py       # initialize() / configure() / get_project()
├── _config.py        # global project-id state
├── constants.py      # collection IDs, band maps, scale factors, mask thresholds, seasons
├── compositing.py    # single, period (annual/monthly), and seasonal composites
├── io.py             # exports to Drive / GCS / EE assets, task status, GeoTIFF/shapefile uploads
├── utils.py          # date validation/windows, clipping, joins, reducers, resampling
├── vectors.py        # local vector files -> ee.Geometry / site FeatureCollections
├── zonal.py          # region reductions, sampling, class areas, histograms
├── thresholding.py   # Otsu / edge-based Otsu adaptive thresholds
├── workflows.py      # end-to-end site timeseries, baseline assessment
├── sensors/          # per-sensor masking.py + preprocessing.py, plus indices.py,
│                     #   masking.py (shared helpers), texture.py, and assets.py
│                     #   (uploaded-asset ID resolution and pre-flight checks)
├── landtrendr/       # LandTrendr temporal-segmentation method (collection/segmentation/outputs)
└── visualization/    # plots.py, tables.py, vis_params.py
```

Contributor and agent conventions live in `AGENTS.md` (repo-wide) and `docs/subpackages/` (sensors).

## Development

```bash
uv run ruff check src/ tests/      # lint
uv run black --check src/ tests/   # format check
uv run mypy src/                   # type check
uv run pytest                      # full test suite
```

### API reference

Browse every public function's signature and docstring (Args/Returns) as HTML, generated from the code:

```bash
uv run --with pdoc pdoc eetools               # opens a local browser
uv run --with pdoc pdoc eetools -o docs/api   # or write static HTML
```

### Testing

Tests are split by pytest marker:

| Command | What runs |
|---|---|
| `uv run pytest -m "not ee"` | Pure/mock tests only — fast, **no credentials needed** (this is what CI runs) |
| `uv run pytest -m "not slow"` | Adds synthetic-image Earth Engine tests; skips real-dataset network tests |
| `uv run pytest` | Everything |

Earth-Engine-marked tests need an authenticated session. They read the project
from `EE_PROJECT` (or `GOOGLE_CLOUD_PROJECT`) and **skip cleanly** when no session
is available, so the pure tests still run anywhere:

```bash
EE_PROJECT=your-project uv run pytest          # bash
$env:EE_PROJECT="your-project"; uv run pytest  # PowerShell
```

Continuous integration (`.github/workflows/ci.yml`) runs ruff, `black --check`,
mypy, and `pytest -m "not ee"` on Python 3.11 and 3.12.

See [CHANGELOG.md](CHANGELOG.md) for release history.
