import math
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from typing import Any, Literal, cast

import ee

from eetools.compositing import (
    build_period_composites,
    build_seasonal_composites,
)
from eetools.constants import (
    BASELINE_CONTINUOUS_LAYERS,
    BASELINE_EXTRA_LAYER_NAMES,
    BASELINE_LAYER_METADATA,
    BASELINE_LAYER_NAMES,
    BASELINE_RESAMPLE_MAX_PIXELS_CAP,
    DEFAULT_CRS,
    DEFAULT_MIN_PIXELS_PER_REGION,
    ESA_CLASS_MAP,
    UPLOADED_ASSETS,
)
from eetools.io import (
    export_image_list_to_drive,
    export_image_to_gcs,
    export_table_to_drive,
    snapped_transform,
)
from eetools.sensors.assets import resolve_asset_id
from eetools.sensors.bii.preprocessing import get_bii_image
from eetools.sensors.canopy_height.preprocessing import (
    canopy_height_asset_info,
    get_canopy_height,
)
from eetools.sensors.dem.preprocessing import get_terrain
from eetools.sensors.esa.preprocessing import get_land_cover
from eetools.sensors.hansen.preprocessing import (
    get_forest_2000,
    get_forest_loss_image,
    get_forest_loss_year_image,
)
from eetools.sensors.human_modification.preprocessing import get_human_modification
from eetools.sensors.isda.preprocessing import get_soil_carbon
from eetools.sensors.soilgrids.preprocessing import get_soilgrids_wrb
from eetools.vectors import get_sites_geometry
from eetools.zonal import (
    check_region_pixel_coverage,
    image_collection_to_region_stats_fc,
    summarize_class_areas,
)


def _reduce_and_export(
    collection: ee.ImageCollection,
    sites_fc: ee.FeatureCollection,
    bands: list[str],
    scale: int,
    reducers: ee.Reducer | None,
    image_properties: list[str] | None,
    tile_scale: int,
    min_pixels_per_region: float | None,
    export_folder: str,
    file_prefix: str,
) -> ee.FeatureCollection:
    """Check site coverage, reduce composites per site, and export stats to Drive."""
    if min_pixels_per_region is not None:
        check_region_pixel_coverage(
            sites_fc, scale, min_pixels_per_region, stacklevel=4
        )
    stats_fc = image_collection_to_region_stats_fc(
        collection,
        sites_fc,
        bands,
        scale,
        reducers,
        image_properties,
        tile_scale,
    )
    export_table_to_drive(
        collection=stats_fc,
        description=file_prefix,
        folder=export_folder,
        fileNamePrefix=file_prefix,
    )
    return stats_fc


def run_site_timeseries(
    sites_fc: ee.FeatureCollection,
    collection_builder: Callable[
        [ee.Geometry, str | ee.Date, str | ee.Date], ee.ImageCollection
    ],
    bands: list[str],
    start_date: str | ee.Date,
    end_date: str | ee.Date,
    export_folder: str,
    file_prefix: str,
    temporal_scale: str = "annual",
    composite_stat: str = "median",
    reducers: ee.Reducer | None = None,
    *,
    scale: int,
    image_properties: list[str] | None = None,
    tile_scale: int = 4,
    min_pixels_per_region: float | None = DEFAULT_MIN_PIXELS_PER_REGION,
) -> ee.FeatureCollection:
    """Build, composite, reduce and export an annual or monthly spectral timeseries per site.

    The AOI is the union of ``sites_fc``; the stats table is exported to Drive and also returned.
    Example builder: ``partial(get_s2_sr_collection, indices=["NDVI", "EVI"])``.

    Args:
        sites_fc: Site polygons, each with ``site_name``; their union is the AOI passed to the builder.
        collection_builder: ``(aoi, start_date, end_date) -> ee.ImageCollection``, usually a ``functools.partial``
            of a ``get_*_collection`` with sensor kwargs bound; its images must carry ``bands``.
        bands: Bands to composite and reduce; must exist in the built collection (e.g. from its ``indices=``).
        start_date: Collection start, 'YYYY-MM-DD' or ee.Date; passed to the builder and the compositing.
        end_date: Collection end, 'YYYY-MM-DD' or ee.Date.
        export_folder: Drive folder for the output CSV.
        file_prefix: Filename prefix (no extension), also the EE task description.
        temporal_scale: 'annual' (default) or 'monthly'.
        composite_stat: 'mean', 'median' (default), 'sum', 'max', 'min', or 'pNN' (percentile, NN 1–99) within each window.
        reducers: Per-region reducer; None uses mean + stdDev + minMax (``image_collection_to_region_stats_fc``).
        scale: Required reduction scale in metres, an accuracy/EECU trade-off: native for site work (10 m S2,
            30 m HLS/Landsat, 250-500 m MODIS), one step coarser to save EECU, 100-250 m for large regions.
        image_properties: Image properties copied onto each feature; None copies all scalar properties.
        tile_scale: EE tileScale to avoid memory limits (default 4).
        min_pixels_per_region: Warn (``UserWarning``, naming the smallest site and a scale) below this many pixels
            per site (default 4); costs one ``getInfo()``, None skips it.

    Returns:
        Per-site, per-period stats with composite metadata; a Drive table-export task is started as a side effect.

    Raises:
        ValueError: If composite_stat is invalid (use 'pNN' for percentiles with NN 1–99) or temporal_scale is unknown, or scale or min_pixels_per_region is not positive.
    """
    aoi = get_sites_geometry(sites_fc)
    collection = collection_builder(aoi, start_date, end_date)
    composites = build_period_composites(
        collection, bands, start_date, end_date, temporal_scale, composite_stat
    )
    return _reduce_and_export(
        composites,
        sites_fc,
        bands,
        scale,
        reducers,
        image_properties,
        tile_scale,
        min_pixels_per_region,
        export_folder,
        file_prefix,
    )


# --------------------------------------------------------------------------- #
# Baseline assessment                                                         #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class BaselineLayerSpec:
    """One static baseline layer: how to build it, how to export it, and its
    dataset metadata for a data register.

    Attributes:
        name: Registry key (also the export file name).
        builder: Callable(region) -> unclipped single-band ee.Image. The region is passed for builders that need it; most ignore it.
        export_scale_m: Default export pixel size in metres.
        native_scale_m: Source pixel size; exports coarser than this are aggregated with ``resample``.
        categorical: Class codes (exported as int16) rather than continuous values (float32).
        resample: Aggregation when coarsening: ``"mean"`` (continuous), ``"mode"`` (categorical) or ``"nearest"`` (no aggregation).
        dataset_id: Source EE asset / collection ID.
        version: Dataset version or epoch.
        licence: Licence / terms of use.
        unit: Unit of the band values.
        band: Output band name.
    """

    name: str
    builder: Callable[[ee.Geometry], ee.Image]
    export_scale_m: float
    native_scale_m: float
    categorical: bool
    resample: Literal["mean", "mode", "nearest"]
    dataset_id: str
    version: str
    licence: str
    unit: str
    band: str


def _terrain_band(band: str) -> Callable[[ee.Geometry], ee.Image]:
    def _build(region: ee.Geometry) -> ee.Image:
        return get_terrain().select(band)

    return _build


_BASELINE_BUILDERS: dict[str, Callable[[ee.Geometry], ee.Image]] = {
    "dem": _terrain_band("elevation"),
    "slope": _terrain_band("slope"),
    "hillshade": _terrain_band("hillshade"),
    "canopy_height": lambda region: get_canopy_height(pin_projection=True),
    "land_cover": lambda region: get_land_cover(pin_projection=True),
    "soil_carbon": lambda region: get_soil_carbon(),
    "bii_all": lambda region: get_bii_image("1km").select("BII All"),
    "forest_2000": lambda region: get_forest_2000(),
    "forest_loss": lambda region: get_forest_loss_image(),
    "forest_lossyear": lambda region: get_forest_loss_year_image(),
    "soilgrids_wrb": lambda region: get_soilgrids_wrb(),
    "human_modification": lambda region: get_human_modification(),
}


def _build_registry() -> dict[str, BaselineLayerSpec]:
    registry: dict[str, BaselineLayerSpec] = {}
    for name, meta in BASELINE_LAYER_METADATA.items():
        fields = cast(dict[str, Any], meta)
        registry[name] = BaselineLayerSpec(
            name=name, builder=_BASELINE_BUILDERS[name], **fields
        )
    expected = list(BASELINE_LAYER_NAMES) + list(BASELINE_EXTRA_LAYER_NAMES)
    if list(registry) != expected:  # constants out of sync: fail at import
        raise RuntimeError(
            f"BASELINE_LAYER_METADATA keys {list(registry)} != {expected}."
        )
    return registry


# Every static baseline layer, keyed by name, in canonical order: the nine default
# layers (BASELINE_LAYER_NAMES) then the opt-in extras (BASELINE_EXTRA_LAYER_NAMES).
BASELINE_LAYER_REGISTRY: dict[str, BaselineLayerSpec] = _build_registry()


def _resolve_layer_names(layers: Sequence[str] | None) -> list[str]:
    names = list(BASELINE_LAYER_NAMES) if layers is None else list(layers)
    unknown = [name for name in names if name not in BASELINE_LAYER_REGISTRY]
    if unknown:
        raise ValueError(
            f"Unknown baseline layer(s) {unknown}; "
            f"choose from {list(BASELINE_LAYER_REGISTRY)}."
        )
    return names


def baseline_layer_register(
    layers: Sequence[str] | None = None, *, chm_asset: str | None = None
) -> list[dict]:
    """Dataset metadata of baseline layers, one row per layer, for a data register.

    Args:
        layers: Registry keys; defaults to every layer in ``BASELINE_LAYER_REGISTRY``.
        chm_asset: Canopy height asset passed to ``build_baseline_layers``. When given, the ``canopy_height`` row's dataset_id, version and licence come from ``canopy_height_asset_info`` (one ``ee.data.getAsset`` call), so the register names the CHM that was actually used. None keeps Meta v1.

    Returns:
        list[dict]. Per layer: name, dataset_id, version, licence, unit, band, categorical, native_scale_m, export_scale_m, resample. Uploaded assets get their full ID, or the project-relative one when no project is configured.

    Raises:
        ValueError: If a name is not in the registry, or ``chm_asset`` cannot be read.
    """
    names = list(BASELINE_LAYER_REGISTRY) if layers is None else layers
    rows = []
    for name in _resolve_layer_names(names):
        spec = BASELINE_LAYER_REGISTRY[name]
        if name == "canopy_height" and chm_asset is not None:
            info = canopy_height_asset_info(chm_asset)
            spec = replace(
                spec,
                dataset_id=info["dataset_id"],
                version=info["version"],
                licence=info["licence"],
            )
        elif name in UPLOADED_ASSETS:
            # No project: keep the project-relative ID so the register stays offline.
            with suppress(ValueError):
                spec = replace(spec, dataset_id=resolve_asset_id(name))
        rows.append(
            {
                "name": spec.name,
                "dataset_id": spec.dataset_id,
                "version": spec.version,
                "licence": spec.licence,
                "unit": spec.unit,
                "band": spec.band,
                "categorical": spec.categorical,
                "native_scale_m": spec.native_scale_m,
                "export_scale_m": spec.export_scale_m,
                "resample": spec.resample,
            }
        )
    return rows


def build_baseline_layers(
    region: ee.Geometry | None = None,
    layers: Sequence[str] | None = None,
    clip: bool = False,
    *,
    chm_asset: str | None = None,
) -> dict[str, ee.Image]:
    """Build static baseline layers from the registry over a region.

    Layers are unclipped unless ``clip=True``; pass the study extent as the export region.
    See :func:`run_baseline_assessment` for the full build -> summarize -> export workflow.

    Args:
        region: Region the layers are built for (and clipped to when ``clip=True``).
        layers: Registry keys to build; defaults to the nine ``BASELINE_LAYER_NAMES`` (dem, slope, hillshade, canopy_height, land_cover, soil_carbon, bii_all, forest_2000, forest_loss); opt-in extras are ``BASELINE_EXTRA_LAYER_NAMES``.
        clip: Clip every layer to ``region`` (default False; before 0.7.1 layers were always clipped).
        chm_asset: EE ID of the canopy height image or collection for the ``canopy_height`` layer (e.g. a project's CHMv2 clip); None (default) keeps Meta v1. Pass the same ID to ``baseline_layer_register`` so the register names it.

    Returns:
        dict mapping each requested layer name to a single-band ee.Image.

    Raises:
        ValueError: If a layer name is unknown or ``region`` is missing when ``clip=True``.
    """
    if clip and region is None:
        raise ValueError("clip=True needs a region.")
    out: dict[str, ee.Image] = {}
    for name in _resolve_layer_names(layers):
        if name == "canopy_height" and chm_asset is not None:
            image = get_canopy_height(pin_projection=True, asset=chm_asset)
        else:
            image = BASELINE_LAYER_REGISTRY[name].builder(cast(ee.Geometry, region))
        out[name] = image.clip(region) if clip else image
    return out


def summarize_baseline_layers(
    sites_fc: ee.FeatureCollection,
    layers: dict[str, ee.Image],
    scale_continuous: int = 30,
    scale_landcover: int = 10,
    crs: str = DEFAULT_CRS,
    tile_scale: int = 4,
    include_landcover_areas: bool = True,
) -> ee.FeatureCollection:
    """Summarize baseline layers per site: continuous-layer stats plus optional land-cover areas.

    Continuous layers (``BASELINE_CONTINUOUS_LAYERS``) get mean/median/min/max/stdDev; class areas (m^2)
    are added by a second ``reduceRegions`` pass over the first pass's output, so no join is needed.

    Args:
        sites_fc: Site polygons to summarize over.
        layers: Output of :func:`build_baseline_layers`; needs every ``BASELINE_CONTINUOUS_LAYERS`` key,
            plus 'land_cover' when include_landcover_areas is True.
        scale_continuous: Continuous-layer reduction scale in metres (default 30).
        scale_landcover: Class-area reduction scale in metres (default 10, ESA WorldCover native).
        crs: CRS for both reductions (default DEFAULT_CRS).
        tile_scale: EE tileScale to avoid memory limits (default 4).
        include_landcover_areas: Add one ``<class>_area_m2`` per ``ESA_CLASS_MAP`` entry via summarize_class_areas
            (default True).

    Returns:
        One feature per site with its original properties, the per-layer stats and, if requested, the class areas.
    """
    continuous_stack = ee.Image.cat(
        [layers[name].rename(name) for name in BASELINE_CONTINUOUS_LAYERS]
    )
    reducer = (
        ee.Reducer.mean()
        .combine(ee.Reducer.median(), sharedInputs=True)
        .combine(ee.Reducer.minMax(), sharedInputs=True)
        .combine(ee.Reducer.stdDev(), sharedInputs=True)
    )
    stats_fc = continuous_stack.reduceRegions(
        collection=sites_fc,
        reducer=reducer,
        scale=scale_continuous,
        crs=crs,
        tileScale=tile_scale,
    )

    if include_landcover_areas:
        stats_fc = summarize_class_areas(
            regions_fc=stats_fc,
            classified_image=layers["land_cover"],
            class_map=ESA_CLASS_MAP,
            scale=scale_landcover,
            crs=crs,
            tile_scale=tile_scale,
        )

    return stats_fc


def _prepare_baseline_export(image: ee.Image, name: str, scale: float) -> ee.Image:
    # Aggregate (mean / mode) when exporting coarser than the source; at or below
    # native scale EE's default nearest-neighbour resampling is used. Layers not in
    # the registry are exported as they are.
    spec = BASELINE_LAYER_REGISTRY.get(name)
    if spec is None or spec.resample == "nearest":
        return image
    ratio = scale / spec.native_scale_m
    if ratio <= 1.001:
        return image
    reducer = ee.Reducer.mean() if spec.resample == "mean" else ee.Reducer.mode()
    max_pixels = min(math.ceil(ratio + 1) ** 2, BASELINE_RESAMPLE_MAX_PIXELS_CAP)
    return image.reduceResolution(reducer=reducer, maxPixels=max_pixels)


def export_baseline_layers(
    layers: dict[str, ee.Image],
    region: ee.Geometry | None = None,
    export_folder: str | None = None,
    layer_names: list[str] | None = None,
    scale_dict: dict[str, float] | None = None,
    crs: str = DEFAULT_CRS,
    *,
    dest: Literal["drive", "gcs"] = "drive",
    bucket: str | None = None,
    prefix: str | None = None,
    skip_existing: bool = True,
    start: bool = True,
) -> dict[str, Any]:
    """Export baseline layers, one GeoTIFF per layer, to Drive or Cloud Storage.

    Each layer uses its registry ``export_scale_m`` (or ``scale_dict``); coarser than native, it is first
    aggregated with ``reduceResolution`` (mean for continuous, mode for categorical layers).

    Args:
        layers: Output of :func:`build_baseline_layers`.
        region: Export region shared by every layer (e.g. bbox of all sites + buffer).
        export_folder: Google Drive folder (required for ``dest="drive"``).
        layer_names: Layer keys to export; defaults to every key of ``layers``.
        scale_dict: Per-layer export scale in metres; layers it omits use the registry ``export_scale_m``.
        crs: Output CRS (default DEFAULT_CRS); ``dest="gcs"`` needs a projected CRS, since scales are metres.
        dest: ``"drive"`` (default) or ``"gcs"``: COGs at ``gs://<bucket>/<prefix>/<layer>.tif`` on the
            ``snapped_transform`` grid, categorical int16 (no-data -32768), continuous float32 (-9999).
        bucket: Cloud Storage bucket (required for ``dest="gcs"``).
        prefix: Object prefix (required for ``dest="gcs"``).
        skip_existing: ``dest="gcs"`` only: skip layers whose tif already exists.
        start: ``dest="gcs"`` only: start the tasks (Drive tasks always start).

    Returns:
        dict mapping each exported layer name to its ee.batch.Task (``None`` for a skipped GCS layer).

    Raises:
        ValueError: If a layer is missing from ``layers``, has no scale (not in the registry or ``scale_dict``), ``dest`` is unknown, a destination argument is missing, or ``dest="gcs"`` is used with EPSG:4326.
    """
    if region is None:
        raise ValueError("region is required.")
    names = list(layers) if layer_names is None else list(layer_names)
    missing_layers = [name for name in names if name not in layers]
    if missing_layers:
        raise ValueError(f"Layer(s) not found in layers dict: {missing_layers}")
    scales = {
        name: spec.export_scale_m for name, spec in BASELINE_LAYER_REGISTRY.items()
    }
    if scale_dict is not None:
        scales.update(scale_dict)
    missing_scales = [name for name in names if name not in scales]
    if missing_scales:
        raise ValueError(f"Layer(s) not found in scale_dict: {missing_scales}")

    prepared = [
        (name, _prepare_baseline_export(layers[name], name, scales[name]), scales[name])
        for name in names
    ]

    if dest == "drive":
        if export_folder is None:
            raise ValueError('export_folder is required for dest="drive".')
        tasks = export_image_list_to_drive(
            images=[(image, name, scale) for name, image, scale in prepared],
            aoi=region,
            folder=export_folder,
            crs=crs,
        )
        return dict(zip(names, tasks))

    if dest != "gcs":
        raise ValueError(f'dest must be "drive" or "gcs", got {dest!r}.')
    if bucket is None or prefix is None:
        raise ValueError('bucket and prefix are required for dest="gcs".')
    if crs.upper() == "EPSG:4326":
        raise ValueError(
            'dest="gcs" needs a projected crs (e.g. the project UTM zone): '
            "scales are in metres and the grid is snapped in crs units."
        )
    transforms: dict[float, list[float]] = {}
    result: dict[str, Any] = {}
    for name, image, scale in prepared:
        if scale not in transforms:  # one small getInfo per distinct scale
            transforms[scale] = snapped_transform(region, crs, scale)
        spec = BASELINE_LAYER_REGISTRY.get(name)
        categorical = spec.categorical if spec is not None else False
        result[name] = export_image_to_gcs(
            image,
            region,
            bucket=bucket,
            file_name_prefix=f"{prefix}/{name}",
            crs=crs,
            crs_transform=transforms[scale],
            dtype="int16" if categorical else "float32",
            skip_existing=skip_existing,
            start=start,
        )
    return result


def run_baseline_assessment(
    sites_fc: ee.FeatureCollection,
    export_folder: str,
    layer_names: list[str] | None = None,
    scale_dict: dict[str, float] | None = None,
    crs: str = DEFAULT_CRS,
    scale_continuous: int = 30,
    scale_landcover: int = 10,
    tile_scale: int = 4,
    include_landcover_areas: bool = True,
    export_summary: bool = True,
    summary_file_prefix: str = "baseline_site_summaries",
    *,
    chm_asset: str | None = None,
) -> tuple[dict[str, ee.Image], ee.FeatureCollection]:
    """Build, summarize and export the static baseline layers for a set of sites.

    Chains :func:`build_baseline_layers`, :func:`summarize_baseline_layers` and :func:`export_baseline_layers`
    over the union of ``sites_fc``; by default the summary table is also exported to Drive as a CSV.

    Args:
        sites_fc: Site polygons; their union is the AOI for every layer.
        export_folder: Drive folder for the rasters and the summary CSV.
        layer_names: Layer keys to export as rasters; default every ``BASELINE_LAYER_NAMES`` key. The returned
            layers and summary always cover the full stack.
        scale_dict: Per-layer raster scale in metres; omitted layers use the registry ``export_scale_m``.
            Pass ``DEFAULT_BASELINE_EXPORT_SCALE`` for the pre-0.7.1 uniform 30 m.
        crs: CRS for the raster and summary exports (default DEFAULT_CRS).
        scale_continuous: Per-site continuous-layer summary scale in metres (default 30).
        scale_landcover: Per-site class-area summary scale in metres (default 10).
        tile_scale: EE tileScale for both summary reductions (default 4).
        include_landcover_areas: Include one ``<class>_area_m2`` per ``ESA_CLASS_MAP`` entry (default True).
        export_summary: Export the per-site summary CSV to export_folder (default True).
        summary_file_prefix: Summary CSV filename prefix and task description (default 'baseline_site_summaries').
        chm_asset: Canopy height asset for ``canopy_height`` (see :func:`build_baseline_layers`); None keeps Meta v1.

    Returns:
        (layers, summary_fc); raster and (if requested) summary export tasks are started as a side effect.
    """
    aoi = get_sites_geometry(sites_fc)
    layers = build_baseline_layers(aoi, clip=True, chm_asset=chm_asset)

    summary_fc = summarize_baseline_layers(
        sites_fc=sites_fc,
        layers=layers,
        scale_continuous=scale_continuous,
        scale_landcover=scale_landcover,
        crs=crs,
        tile_scale=tile_scale,
        include_landcover_areas=include_landcover_areas,
    )

    export_baseline_layers(
        layers=layers,
        region=aoi,
        export_folder=export_folder,
        layer_names=layer_names,
        scale_dict=scale_dict,
        crs=crs,
    )

    if export_summary:
        export_table_to_drive(
            collection=summary_fc,
            description=summary_file_prefix,
            folder=export_folder,
            fileNamePrefix=summary_file_prefix,
        )

    return layers, summary_fc


def run_seasonal_site_timeseries(
    sites_fc: ee.FeatureCollection,
    collection_builder: Callable[
        [ee.Geometry, str | ee.Date, str | ee.Date], ee.ImageCollection
    ],
    bands: list[str],
    start_date: str | ee.Date,
    end_date: str | ee.Date,
    start_year: int,
    end_year: int,
    season_months: tuple[int, int],
    season_name: str,
    export_folder: str,
    file_prefix: str,
    composite_stat: str = "median",
    reducers: ee.Reducer | None = None,
    *,
    scale: int,
    image_properties: list[str] | None = None,
    tile_scale: int = 4,
    min_pixels_per_region: float | None = DEFAULT_MIN_PIXELS_PER_REGION,
) -> ee.FeatureCollection:
    """Build, composite, reduce and export a per-year seasonal spectral timeseries per site.

    Seasonal sibling of :func:`run_site_timeseries`: the builder's ``[start_date, end_date)`` collection is
    cut into ``season_months`` windows per year; a wider date range is safe (only the season months are used).

    Args:
        sites_fc: Site polygons; their union is the AOI passed to the builder.
        collection_builder: ``(aoi, start_date, end_date) -> ee.ImageCollection``.
        bands: Bands to composite and reduce.
        start_date: Raw collection start passed to the builder; at least as early as the first season.
        end_date: Raw collection end passed to the builder; at least as late as the last season.
        start_year: First season year, inclusive.
        end_year: Last season year, inclusive.
        season_months: Inclusive 1-based ``(start, end)`` months, e.g. ``(3, 5)``; cross-year seasons are not supported.
        season_name: Label stored as the ``season`` property (e.g. 'wet', 'dry').
        export_folder: Drive folder for the output CSV.
        file_prefix: Filename prefix (no extension), also the EE task description.
        composite_stat: 'mean', 'median' (default), 'sum', 'max', 'min', or 'pNN' (percentile, NN 1–99) within each season window.
        reducers: Per-region reducer; None uses mean + stdDev + minMax.
        scale: Required reduction scale in metres; see :func:`run_site_timeseries` for guidance.
        image_properties: Image properties copied onto each feature; None copies all scalar properties.
        tile_scale: EE tileScale (default 4).
        min_pixels_per_region: Warn below this many pixels per site (default 4); None skips the check.

    Returns:
        Per-site, per-year stats with ``year``, ``season``, ``season_months`` and ``composite_stat``; a Drive export starts.

    Raises:
        ValueError: If composite_stat is invalid (use 'pNN' for percentiles with NN 1–99), season_months is not a valid in-year pair, or scale or min_pixels_per_region is not positive.
    """
    aoi = get_sites_geometry(sites_fc)
    collection = collection_builder(aoi, start_date, end_date)
    composites = build_seasonal_composites(
        collection,
        bands,
        start_year,
        end_year,
        season_months,
        season_name,
        composite_stat,
    )
    return _reduce_and_export(
        composites,
        sites_fc,
        bands,
        scale,
        reducers,
        image_properties,
        tile_scale,
        min_pixels_per_region,
        export_folder,
        file_prefix,
    )
