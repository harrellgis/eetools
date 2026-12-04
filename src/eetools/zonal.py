import math
import warnings
from collections.abc import Callable, Sequence
from typing import Literal, cast

import ee

from eetools.constants import (
    DEFAULT_MAX_PIXELS,
    DEFAULT_MIN_PIXELS_PER_REGION,
    REGION_AREA_MAX_ERROR_M,
    SCENE_TABLE_DEFAULT_NAME,
    SCENE_TABLE_FRACTION_COLUMNS,
    SCENE_TABLE_ID_COLUMNS,
)
from eetools.io import export_csv_table, validate_table_dest
from eetools.utils import validate_year_order

# --------------------------------------------------------------------------- #
# Region size vs. scale check                                                 #
# --------------------------------------------------------------------------- #


def _validate_positive(name: str, value: float) -> None:
    if value <= 0:
        raise ValueError(f"{name} must be positive, got {value}")


def small_region_warning_message(
    areas_m2: list[float],
    names: list[str],
    scale: float,
    min_pixels_per_region: float = DEFAULT_MIN_PIXELS_PER_REGION,
) -> str | None:
    """Build the small-region warning text from client-side region areas.

    Pure-Python core of :func:`check_region_pixel_coverage` (no Earth Engine
    calls), so it can be tested, and reused when areas are already known locally.

    Args:
        areas_m2: Region areas in square metres.
        names: Region labels, aligned with ``areas_m2``.
        scale: Pixel scale in metres that the reduction will use.
        min_pixels_per_region: Minimum number of ``scale``-sized pixels each region
            should cover (default 4).

    Returns:
        The warning message naming the smallest region and a suggested scale, or
        None when every region covers at least ``min_pixels_per_region`` pixels
        (or ``areas_m2`` is empty).

    Raises:
        ValueError: If ``scale`` or ``min_pixels_per_region`` is not positive, or
            if ``areas_m2`` and ``names`` differ in length.
    """
    _validate_positive("scale", scale)
    _validate_positive("min_pixels_per_region", min_pixels_per_region)
    if len(areas_m2) != len(names):
        raise ValueError("areas_m2 and names must have the same length")

    pixel_area = float(scale) ** 2
    small = [
        (area, name)
        for area, name in zip(areas_m2, names, strict=True)
        if area < min_pixels_per_region * pixel_area
    ]
    if not small:
        return None

    min_area, min_name = min(small, key=lambda pair: pair[0])
    suggested = max(1, math.floor(math.sqrt(min_area / min_pixels_per_region)))
    return (
        f"{len(small)} of {len(areas_m2)} region(s) cover fewer than "
        f"{min_pixels_per_region:g} pixels at scale={scale:g} m. Smallest: "
        f"{min_name!r} ({min_area / 1e4:.2f} ha, ~{min_area / pixel_area:.2g} "
        f"pixels). Its statistics come mostly from outside the region, and nearby "
        f"regions may get near-identical values. Use scale <= {suggested} m if the "
        f"input's native resolution allows it (e.g. 10 m Sentinel-2, 30 m "
        f"HLS/Landsat)."
    )


def check_region_pixel_coverage(
    regions: ee.Geometry | ee.Feature | ee.FeatureCollection,
    scale: float,
    min_pixels_per_region: float = DEFAULT_MIN_PIXELS_PER_REGION,
    name_field: str = "site_name",
    stacklevel: int = 2,
) -> str | None:
    """Warn when any region covers too few pixels at the reduction scale.

    Earth Engine can still reduce small regions from a coarse pyramid footprint extending beyond their boundaries.
    Fetch geodesic areas with one ``getInfo()`` call; call only from client-side code.

    Args:
        regions: A single region or a collection of regions to check.
        scale: Reduction pixel size in metres.
        min_pixels_per_region: Minimum area in scale-sized pixels (default 4).
        name_field: Label property for warnings (default ``site_name``); falls back to ``system:index``.
        stacklevel: Warning location (default 2, the caller of this function).

    Returns:
        The message if a ``UserWarning`` was issued, otherwise None.

    Raises:
        ValueError: If scale or the minimum pixel count is not positive.
        ee.EEException: If the region areas cannot be computed.
    """
    _validate_positive("scale", scale)
    _validate_positive("min_pixels_per_region", min_pixels_per_region)

    if isinstance(regions, ee.FeatureCollection):

        def _area_feature(feature: ee.Feature) -> ee.Feature:
            feature = ee.Feature(feature)
            name = ee.Algorithms.If(
                feature.propertyNames().contains(name_field),
                feature.get(name_field),
                feature.get("system:index"),
            )
            return ee.Feature(
                None,
                {
                    "area": feature.geometry().area(REGION_AREA_MAX_ERROR_M),
                    "name": name,
                },
            )

        area_fc = regions.map(_area_feature)
        info = cast(
            dict,
            ee.Dictionary(
                {
                    "areas": area_fc.aggregate_array("area"),
                    "names": area_fc.aggregate_array("name"),
                }
            ).getInfo(),
        )
        areas = [float(a) for a in info["areas"]]
        names = [str(n) for n in info["names"]]
    else:
        geometry = regions.geometry() if isinstance(regions, ee.Feature) else regions
        area = ee.Geometry(geometry).area(REGION_AREA_MAX_ERROR_M).getInfo()
        areas = [float(cast(float, area))]
        names = ["region"]

    message = small_region_warning_message(areas, names, scale, min_pixels_per_region)
    if message is not None:
        warnings.warn(message, UserWarning, stacklevel=stacklevel)
    return message


# --------------------------------------------------------------------------- #
# Zonal reduction — single region                                             #
# --------------------------------------------------------------------------- #


def reduce_image_over_region(
    image: ee.Image,
    region: ee.Geometry,
    bands: list[str],
    reducer: ee.Reducer | None = None,
    *,
    scale: int,
    tile_scale: int = 4,
) -> ee.Feature:
    """Reduce an image over a region and attach the statistics to a feature.

    For client-side size checks, call ``check_region_pixel_coverage`` separately or use
    ``collection_to_region_timeseries``; it does not check region size, so it can run inside ``.map()``.

    Args:
        image: Source of band values and scalar non-system properties.
        region: Boundary over which to reduce the pixels.
        bands: Bands to include in the reduction.
        reducer: Per-band statistic; defaults to the mean.
        scale: Required pixel size in metres; use the native scale for sites (10 m Sentinel-2, 30 m HLS/Landsat, 250–500 m MODIS),
            a coarser scale to save EECU (e.g. 60 m for HLS), or 100–250 m for large regions.
        tile_scale: EE tile scale for avoiding memory limits (default 4).

    Returns:
        A feature with scalar non-system image properties and band statistics, with statistics winning name clashes.
    """
    image = ee.Image(image).select(bands)
    reducer = reducer or ee.Reducer.mean()

    stats = image.reduceRegion(
        reducer=reducer,
        geometry=region,
        scale=scale,
        maxPixels=int(DEFAULT_MAX_PIXELS),
        tileScale=tile_scale,
    )

    props = image.toDictionary().combine(stats, overwrite=True)

    return ee.Feature(None, props)


def collection_to_region_timeseries(
    collection: ee.ImageCollection,
    region: ee.Geometry,
    bands: list[str],
    reducer: ee.Reducer | None = None,
    *,
    scale: int,
    tile_scale: int = 4,
    min_pixels_per_region: float | None = DEFAULT_MIN_PIXELS_PER_REGION,
) -> ee.FeatureCollection:
    """Reduce every image in a collection over a region and return a long-format
    FeatureCollection timeseries.

    Args:
        collection: ee.ImageCollection to reduce; images should carry temporal metadata properties.
        region: Region geometry as ee.Geometry.
        bands: List of band names to include in each reduction.
        reducer: ee.Reducer to apply per image; defaults to ee.Reducer.mean().
        scale: Required keyword. Pixel scale in metres for each reduceRegion call. Use the input's native scale for site-scale work (10 m Sentinel-2, 30 m HLS/Landsat, 250-500 m MODIS), or one step coarser (e.g. 60 m for HLS) to save EECU; 100-250 m suits large-region summaries.
        tile_scale: EE tileScale parameter to avoid memory limits (default 4).
        min_pixels_per_region: Warn (``UserWarning``) if the region covers fewer than this many ``scale``-sized pixels (default 4). The check costs one ``getInfo()`` round trip; pass None to skip it.

    Returns:
        ee.FeatureCollection with one feature per image, each containing temporal metadata and per-band reduction results.

    Raises:
        ValueError: If ``scale`` or ``min_pixels_per_region`` is not positive.
    """
    if min_pixels_per_region is not None:
        check_region_pixel_coverage(region, scale, min_pixels_per_region, stacklevel=3)

    collection = ee.ImageCollection(collection)
    reducer = reducer or ee.Reducer.mean()

    fc = collection.map(
        lambda image: reduce_image_over_region(
            image=ee.Image(image),
            region=region,
            bands=bands,
            reducer=reducer,
            scale=scale,
            tile_scale=tile_scale,
        )
    )

    return ee.FeatureCollection(fc)


# --------------------------------------------------------------------------- #
# Zonal reduction — multiple regions                                          #
# --------------------------------------------------------------------------- #


def image_collection_to_region_stats_fc(
    collection: ee.ImageCollection,
    regions_fc: ee.FeatureCollection,
    bands: list[str],
    scale: int,
    reducers: ee.Reducer | None = None,
    image_properties: list[str] | None = None,
    tile_scale: int = 4,
    crs: str | None = None,
) -> ee.FeatureCollection:
    """Reduce each image in a collection over polygon regions and return a flat
    FeatureCollection of per-region statistics.

    Args:
        collection: ee.ImageCollection to reduce.
        regions_fc: ee.FeatureCollection of polygon regions to reduce over.
        bands: List of band names to include in the reduction.
        scale: Pixel scale in metres for the reduceRegions call.
        reducers: ee.Reducer to apply; defaults to mean combined with stdDev and minMax.
        image_properties: List of image properties to copy onto each output feature; when None (default), all scalar image properties are copied via image.toDictionary().
        tile_scale: EE tileScale parameter to avoid memory limits (default 4).
        crs: Optional reduction CRS, e.g. a project UTM zone so ``scale`` pixels sit on its grid (default None: EE picks the image's, which for composites is WGS84).

    Returns:
        ee.FeatureCollection of region-level statistics, one feature per region per image, with image properties attached.
    """
    if reducers is None:
        reducers = (
            ee.Reducer.mean()
            .combine(ee.Reducer.stdDev(), sharedInputs=True)
            .combine(ee.Reducer.minMax(), sharedInputs=True)
        )

    def _reduce_image(image: ee.Image) -> ee.FeatureCollection:
        image = ee.Image(image)
        props = (
            image.toDictionary()
            if image_properties is None
            else image.toDictionary(image_properties)
        )
        fc = image.select(bands).reduceRegions(
            collection=regions_fc,
            reducer=reducers,
            scale=scale,
            crs=crs,
            tileScale=tile_scale,
        )
        return fc.map(lambda f: ee.Feature(f).setMulti(props))

    return ee.FeatureCollection(collection.map(_reduce_image).flatten())


def annual_region_table(
    image_for_year: Callable[[int], ee.Image],
    regions_fc: ee.FeatureCollection,
    start_year: int,
    end_year: int,
    *,
    reducer: ee.Reducer,
    scale: float,
    value_name: str,
    id_property: str = "site_id",
    tile_scale: int = 4,
) -> ee.FeatureCollection:
    """Reduce one image per year over each region.

    Args:
        image_for_year: Build a single-band image for the given year.
        regions_fc: Regions to reduce over.
        start_year: First year, inclusive.
        end_year: Last year, inclusive.
        reducer: Single-input, single-output reducer to apply.
        scale: Reduction pixel scale in metres.
        value_name: Output column for the reduced value.
        id_property: Region property to copy into the region_id column.
        tile_scale: Earth Engine reduction tile scale.

    Returns:
        Geometry-free rows with region_id, year, and value_name, in year order.

    Raises:
        ValueError: If end_year precedes start_year or scale is nonpositive.
    """
    validate_year_order(start_year, end_year)
    _validate_positive("scale", scale)
    output_name = ee.List(reducer.getOutputs()).get(0)
    tables = []
    for year in range(start_year, end_year + 1):
        reduced = image_for_year(year).reduceRegions(
            collection=regions_fc, reducer=reducer, scale=scale, tileScale=tile_scale
        )
        tables.append(
            reduced.map(
                lambda f, year=year: ee.Feature(
                    None,
                    {
                        "region_id": f.get(id_property),
                        "year": year,
                        value_name: f.get(output_name),
                    },
                )
            )
        )
    return ee.FeatureCollection(tables).flatten()


def image_collection_to_sample_fc(
    collection: ee.ImageCollection,
    regions_fc: ee.FeatureCollection,
    bands: list[str],
    scale: int,
    region_properties: list[str] | None = None,
    image_properties: list[str] | None = None,
    tile_scale: int = 4,
    geometries: bool = False,
) -> ee.FeatureCollection:
    """Sample every image in an ImageCollection over polygon regions and return a flat
    FeatureCollection of pixel samples.

    Args:
        collection: ee.ImageCollection to sample.
        regions_fc: ee.FeatureCollection of polygon regions to sample over.
        bands: List of band names to include in the samples.
        scale: Pixel scale in metres for the sampleRegions call.
        region_properties: List of region feature properties to copy onto each sample (default ['site_name']).
        image_properties: List of image properties to copy onto each sample; when None (default), all scalar image properties are copied via image.toDictionary().
        tile_scale: EE tileScale parameter to avoid memory limits (default 4).
        geometries: If True, include pixel geometries in the output features (default False).

    Returns:
        ee.FeatureCollection of pixel-level samples, one feature per pixel per image per region, with both region and image properties attached.
    """
    if region_properties is None:
        region_properties = ["site_name"]

    def _sample_image(image: ee.Image) -> ee.FeatureCollection:
        image = ee.Image(image)
        props = (
            image.toDictionary()
            if image_properties is None
            else image.toDictionary(image_properties)
        )
        samples = image.select(bands).sampleRegions(
            collection=regions_fc,
            properties=region_properties,
            scale=scale,
            geometries=geometries,
            tileScale=tile_scale,
        )
        return samples.map(lambda f: ee.Feature(f).setMulti(props))

    return ee.FeatureCollection(collection.map(_sample_image).flatten())


# --------------------------------------------------------------------------- #
# Categorical class-area summaries                                             #
# --------------------------------------------------------------------------- #


def summarize_class_areas(
    regions_fc: ee.FeatureCollection,
    classified_image: ee.Image,
    class_map: dict[str, int],
    scale: int,
    crs: str = "EPSG:4326",
    tile_scale: int = 4,
    unmask_value: int = -9999,
) -> ee.FeatureCollection:
    """Sum per-class pixel area in square metres by region.

    Chain after ``image_collection_to_region_stats_fc``, ``reduceRegions`` or a prior call to add areas alongside existing statistics.

    Args:
        regions_fc: Polygons over which to sum areas.
        classified_image: Categorical codes from the first band only, e.g. ESA WorldCover ``land_cover``.
        class_map: Clean class names mapped to class codes, e.g. ``constants.ESA_CLASS_MAP``.
        scale: Reduction pixel size in metres.
        crs: Reduction CRS (default EPSG:4326).
        tile_scale: EE tile scale for avoiding memory limits (default 4).
        unmask_value: Fill for masked pixels before comparison (default -9999); choose a value outside the real class codes.

    Returns:
        The input features with original properties and one ``<class_name>_area_m2`` sum per class.
    """
    band = ee.Image(classified_image).select(0).unmask(unmask_value)

    class_area_bands = [
        ee.Image.pixelArea()
        .multiply(band.eq(class_value))
        .rename(f"{class_name}_area_m2")
        for class_name, class_value in class_map.items()
    ]
    area_stack = ee.Image.cat(class_area_bands)

    return area_stack.reduceRegions(
        collection=regions_fc,
        reducer=ee.Reducer.sum(),
        scale=scale,
        crs=crs,
        tileScale=tile_scale,
    )


# --------------------------------------------------------------------------- #
# Histograms                                                                   #
# --------------------------------------------------------------------------- #


def summarize_collection_histograms(
    collection: ee.ImageCollection,
    band_name: str,
    min_value: float,
    max_value: float,
    steps: int,
    scale: float,
    max_pixels: float = DEFAULT_MAX_PIXELS,
    name_field: str = "site_name",
) -> list[dict]:
    """Compute a fixed-bin histogram of pixel values for each image in an
    ee.ImageCollection.

    Args:
        collection: ee.ImageCollection to summarize.
        band_name: Name of the band to histogram.
        min_value: Lower bound of the histogram range.
        max_value: Upper bound of the histogram range.
        steps: Number of histogram bins.
        scale: Pixel scale in metres for the reduceRegion call.
        max_pixels: Maximum number of pixels to sample per image (default 1e13).
        name_field: Image property used as the label key in each output dict (default 'site_name'); mirrors the name_field convention in clip_image_to_fc.

    Returns:
        list of dicts, one per image, each with keys name_field and 'histogram' (list of [bin_center, count] pairs).
    """

    # Build one feature per image carrying its label and histogram array
    # server-side, then pull the whole collection back in a single getInfo().
    def _histogram_feature(image: ee.Image) -> ee.Feature:
        image = ee.Image(image)
        histogram = image.select(band_name).reduceRegion(
            reducer=ee.Reducer.fixedHistogram(min_value, max_value, steps),
            geometry=image.geometry(),
            scale=scale,
            maxPixels=int(max_pixels),
        )
        return ee.Feature(
            None,
            {
                name_field: image.get(name_field),
                "histogram": histogram.get(band_name),
            },
        )

    fc = ee.FeatureCollection(collection.map(_histogram_feature))
    info = cast(dict, fc.getInfo())
    return [
        {
            name_field: feature["properties"].get(name_field),
            "histogram": feature["properties"].get("histogram"),
        }
        for feature in info["features"]
    ]


# --------------------------------------------------------------------------- #
# Per-scene site table (E8)                                                    #
# --------------------------------------------------------------------------- #
_VALID_BAND = "eetools_valid"  # EE band names may not start with "_"
_FOOTPRINT_BAND = "eetools_footprint"


def scene_property_columns(
    image_properties: Sequence[str], bands: Sequence[str] = ()
) -> dict[str, str]:
    """Column name per scene property for the scene table (client-side, no EE).

    A ``system:`` prefix is dropped (``system:time_start`` -> ``time_start``); other
    names are kept.

    Args:
        image_properties: Image property names.
        bands: The table's band columns, checked for clashes.

    Returns:
        dict. ``{property: column}`` in the given order.

    Raises:
        ValueError: If image_properties is a single string, or a column repeats or clashes with a band or a fixed column.
    """
    if isinstance(image_properties, str):
        raise ValueError("image_properties must be a sequence of property names.")
    cols = {p: p.removeprefix("system:") for p in image_properties}
    taken = [*SCENE_TABLE_ID_COLUMNS, *SCENE_TABLE_FRACTION_COLUMNS, *bands]
    names = list(cols.values())
    clash = sorted({c for c in names if c in taken or names.count(c) > 1})
    if clash:
        raise ValueError(f"image property columns clash with other columns: {clash}")
    return cols


def scene_site_rows(
    collection: ee.ImageCollection,
    regions: ee.FeatureCollection,
    *,
    bands: Sequence[str],
    scale: float,
    id_property: str = "site_id",
    crs: str | None = None,
    image_properties: Sequence[str] = (),
) -> ee.FeatureCollection:
    """Calculate polygon band means and coverage fractions for each overlapping scene.

    ``footprint_frac`` is the share of polygon pixels inside ``image.geometry()``; ``clear_frac``
    is the share of footprint pixels unmasked in the first selected band.

    Args:
        collection: Masked scenes with all requested bands already added (e.g. NIRv); prefiltered scenes produce no rows.
            Use ``get_s2_sr_collection(..., cloud_filter=None)`` to retain every Sentinel-2 scene with cloudy pixels still masked.
        regions: Polygons to reduce; scene-region pairs with zero footprint overlap are dropped.
        bands: Bands to average over valid pixels; a mean is absent when no pixels are valid.
        scale: Required reduction pixel size in metres.
        id_property: Region property written as ``region_id``.
        crs: Reduction CRS; defaults to the image CRS.
        image_properties: Optional extra columns, e.g. ``S2_SCENE_PROPERTIES`` or ``LANDSAT_SCENE_PROPERTIES``.
            ``scene_property_columns`` strips ``system:`` prefixes; missing properties give empty values.

    Returns:
        One geometry-free row per overlap with ``date`` (YYYY-MM-DD), ``scene_id`` (``system:index``), region ID, means, fractions and extra columns.

    Raises:
        ValueError: If bands are empty, scale is not positive, or an image property column clashes with another column.
    """
    bands = list(bands)
    if not bands:
        raise ValueError("bands must name at least one band.")
    _validate_positive("scale", scale)
    prop_cols = scene_property_columns(image_properties, bands)
    regions = ee.FeatureCollection(regions)

    def _per_image(image: ee.Image) -> ee.FeatureCollection:
        image = ee.Image(image)
        selected = image.select(bands)
        # sameFootprint=False: a plain unmask(0) stays masked outside a clipped
        # image's footprint, so the fractions would ignore the uncovered part.
        valid = selected.select(0).mask().gt(0).unmask(0, False).rename(_VALID_BAND)
        footprint = (
            ee.Image.constant(1)
            .clip(image.geometry())
            .unmask(0, False)
            .rename(_FOOTPRINT_BAND)
        )
        # 2 pixels: a reduction pixel can exceed `scale` on the ground in a distorted crs.
        nearby_regions = regions.filterBounds(
            image.geometry().bounds().buffer(2 * scale)
        )
        reduced = (
            selected.addBands(valid)
            .addBands(footprint)
            .reduceRegions(
                collection=nearby_regions,
                reducer=ee.Reducer.mean(),
                scale=scale,
                crs=crs,
            )
        )
        date = image.date().format("YYYY-MM-dd")
        scene_id = image.get("system:index")
        scene_props = {col: image.get(p) for p, col in prop_cols.items()}

        def _row(feature: ee.Feature) -> ee.Feature:
            feature = ee.Feature(feature)
            footprint_frac = ee.Number(feature.get(_FOOTPRINT_BAND))
            props = ee.Dictionary(
                {
                    "date": date,
                    "scene_id": scene_id,
                    "region_id": feature.get(id_property),
                    "footprint_frac": footprint_frac,
                    "clear_frac": ee.Number(feature.get(_VALID_BAND)).divide(
                        footprint_frac
                    ),
                    **scene_props,
                }
            ).combine(feature.toDictionary(bands))
            return ee.Feature(None, props)

        return reduced.filter(ee.Filter.gt(_FOOTPRINT_BAND, 0)).map(_row)

    return ee.FeatureCollection(collection.map(_per_image)).flatten()


def export_scene_site_table(
    collection: ee.ImageCollection,
    regions: ee.FeatureCollection,
    *,
    bands: Sequence[str],
    scale: float,
    id_property: str = "site_id",
    dest: Literal["drive", "gcs"],
    bucket: str | None = None,
    prefix: str,
    name: str = SCENE_TABLE_DEFAULT_NAME,
    crs: str | None = None,
    skip_existing: bool = True,
    start: bool = True,
    image_properties: Sequence[str] = (),
) -> ee.batch.Task | None:
    """Export ``scene_site_rows`` as one CSV.

    Write columns in order: ``date, scene_id, region_id, <bands...>, clear_frac, footprint_frac``,
    then the requested image properties. Band means are empty where no pixels are clear.

    Args:
        collection: Masked scenes with all requested bands already added.
        regions: Polygons to reduce over.
        bands: Bands to average; the first band's mask defines clear pixels.
        scale: Required reduction pixel size in metres.
        id_property: Region property written as ``region_id``.
        dest: ``"drive"`` or ``"gcs"``.
        bucket: Destination bucket (required for GCS; omit ``gs://``).
        prefix: Object prefix in ``gs://<bucket>/<prefix>/<name>.csv``, or Drive folder for ``<name>.csv``.
        name: File name without extension (default ``scene_site_table``).
        crs: Reduction CRS; defaults to the image CRS.
        skip_existing: For GCS, skip if the CSV already exists.
        start: Start the task (default True); False leaves it unstarted.
        image_properties: Extra scene columns (default none), e.g. ``S2_SCENE_PROPERTIES``; see ``scene_site_rows``.

    Returns:
        The export task, or None when skipped.

    Raises:
        ValueError: If bands are empty, scale is not positive, destination is unknown, or GCS is selected without a bucket.
    """
    validate_table_dest(dest, bucket)
    prop_cols = scene_property_columns(image_properties, bands)
    rows = scene_site_rows(
        collection,
        regions,
        bands=bands,
        scale=scale,
        id_property=id_property,
        crs=crs,
        image_properties=list(image_properties),
    )
    selectors = [
        *SCENE_TABLE_ID_COLUMNS,
        *bands,
        *SCENE_TABLE_FRACTION_COLUMNS,
        *prop_cols.values(),
    ]
    return export_csv_table(
        rows,
        dest=dest,
        bucket=bucket,
        prefix=prefix,
        name=name,
        selectors=selectors,
        skip_existing=skip_existing,
        start=start,
    )
