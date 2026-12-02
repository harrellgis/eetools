import datetime as _dt
from collections.abc import Sequence
from typing import cast

import ee

from eetools.constants import DEFAULT_MAX_PIXELS

# --------------------------------------------------------------------------- #
# Private helpers                                                              #
# --------------------------------------------------------------------------- #


def _clip_and_mask_image(image: ee.Image, geometry: ee.Geometry) -> ee.Image:
    aoi_mask = ee.Image.constant(1).clip(geometry).mask()
    return image.updateMask(aoi_mask).clip(geometry)


def _collection_extent(
    collection_ids: str | list[str],
    aoi: ee.Geometry,
    sensor_label: str,
    **extra: ee.ComputedObject,
) -> dict[str, int]:
    """Fetch the AOI collection size, timestamp bounds, and any extra values together."""
    if isinstance(collection_ids, str):
        col = ee.ImageCollection(collection_ids).filterBounds(aoi)
    else:
        cols = [ee.ImageCollection(c).filterBounds(aoi) for c in collection_ids]
        col = cols[0]
        for c in cols[1:]:
            col = col.merge(c)

    # Evaluating an ee.Dictionary returns a dictionary, even for an empty collection.
    extent = cast(
        dict[str, int],
        ee.Dictionary(
            {
                "n": col.size(),
                "min": col.aggregate_min("system:time_start"),
                "max": col.aggregate_max("system:time_start"),
                **extra,
            }
        ).getInfo(),
    )
    if extent["n"] == 0:
        raise ValueError(f"No {sensor_label} found for the provided AOI.")
    return extent


def _utc_datetime(ms: int) -> _dt.datetime:
    """Convert milliseconds since the Unix epoch to a UTC datetime."""
    return _dt.datetime.fromtimestamp(ms / 1000, tz=_dt.UTC)


def _utc_day(ms: int) -> str:
    """Format a Unix timestamp in milliseconds as an ISO calendar date in UTC."""
    return _utc_datetime(ms).date().isoformat()


# --------------------------------------------------------------------------- #
# Date windows                                                                 #
# --------------------------------------------------------------------------- #


def get_season_window(
    year: int | ee.Number, start_month: int, end_month: int
) -> tuple[ee.Date, ee.Date]:
    """Build a date window for a season within one calendar year.

    Args:
        year: Calendar year of the season.
        start_month: First month of the season, from 1 to 12.
        end_month: Last month of the season, from 1 to 12.

    Returns:
        The first day of the start month and the exclusive end date after the last month.
    """
    return (
        ee.Date.fromYMD(year, start_month, 1),
        ee.Date.fromYMD(year, end_month, 1).advance(1, "month"),
    )


def get_date_window(
    year_start: int,
    year_end: int,
    season: str,
    season_months: dict[str, tuple[int, int]] | None = None,
) -> tuple[ee.Date, ee.Date]:
    """Compute a season's (start, end) ee.Date window spanning a year range.

    Callers own the meaning of each season (e.g. 'wet' = March-June) via
    ``season_months``; this function only does the year/season -> date arithmetic,
    so it stays agnostic to what a given AOI's seasons are.

    Args:
        year_start: First calendar year of the window (inclusive).
        year_end: Last calendar year of the window (inclusive); may equal year_start.
        season: Season key. 'annual' is always accepted; any other value must be a key in season_months.
        season_months: Mapping of season name to (start_month, end_month), e.g. {'wet': (3, 6), 'dry': (7, 11)}. Not required when season='annual'.

    Returns:
        tuple of (start_date, end_date) as ee.Date. For 'annual', this is Jan 1 of
        year_start through Jan 1 of year_end + 1. Otherwise, it is the season's
        start_month of year_start through the season's end_month of year_end.

    Raises:
        ValueError: If season is not 'annual' and not present in season_months.
    """
    if season == "annual":
        return ee.Date.fromYMD(year_start, 1, 1), ee.Date.fromYMD(year_end + 1, 1, 1)

    if season_months is None or season not in season_months:
        raise ValueError(
            f"Unknown season '{season}': must be 'annual' or a key in season_months."
        )

    start_month, end_month = season_months[season]
    return (
        ee.Date.fromYMD(year_start, start_month, 1),
        ee.Date.fromYMD(year_end, end_month, 1),
    )


def get_available_window(
    collection_ids: str | list[str],
    aoi: ee.Geometry,
    sensor_label: str = "imagery",
) -> tuple[ee.Date, ee.Date]:
    """Get the first and last acquisition dates over an AOI.

    Args:
        collection_ids: EE collection asset ID string, or list of IDs that are merged before checking.
        aoi: Area of interest as ee.Geometry used to filter the collection(s).
        sensor_label: Human-readable sensor name used in the error message (default 'imagery').

    Returns:
        tuple of (earliest_date, latest_date) as ee.Date, from system:time_start over the AOI.

    Raises:
        ValueError: If no images are found for the given AOI.
    """
    extent = _collection_extent(collection_ids, aoi, sensor_label)
    return ee.Date(extent["min"]), ee.Date(extent["max"])


# --------------------------------------------------------------------------- #
# Validation                                                                   #
# --------------------------------------------------------------------------- #


def validate_season_months(
    months: Sequence[int], name: str = "months"
) -> tuple[int, int]:
    """Validate an inclusive month window within a calendar year.

    Args:
        months: Start and end months in calendar order, from 1 to 12.
        name: Argument name to include in validation errors.

    Returns:
        The start and end months as integers.

    Raises:
        ValueError: If the pair has the wrong length, is not whole months, is out of range, or crosses the year end.
    """
    if len(months) != 2:
        raise ValueError(f"{name} must be (start_month, end_month), got {months}.")
    if any(m != int(m) for m in months):
        raise ValueError(f"{name} must be whole months, got {months}.")
    m0, m1 = int(months[0]), int(months[1])
    if not (1 <= m0 <= 12 and 1 <= m1 <= 12):
        raise ValueError(f"{name} must be in 1-12, got {months}.")
    if m0 > m1:
        raise ValueError(
            f"{name} {months} crosses the year end. Seasons stay inside one "
            "calendar year; split a cross-year window into two composites."
        )
    return m0, m1


def validate_collection_date_range(
    collection_id: str | list[str],
    aoi: ee.Geometry,
    start_date: ee.Date,
    end_date: ee.Date,
    sensor_label: str = "imagery",
) -> None:
    """Validate that a requested date window overlaps the available imagery over the AOI.

    Compare the first allowed start day and last allowed end day by UTC calendar date.

    Args:
        collection_id: EE collection asset ID string, or list of IDs that are merged before checking.
        aoi: Area of interest as ee.Geometry used to filter the collection.
        start_date: Requested start as ee.Date, earlier than end_date.
        end_date: Requested end as ee.Date, exclusive as in filterDate and at most
            the day after the last image.
        sensor_label: Human-readable sensor name used in error messages (default 'imagery').

    Raises:
        ValueError: If the range is invalid, outside the available extent, or no images cover the AOI.
    """
    extent = _collection_extent(
        collection_id,
        aoi,
        sensor_label,
        start=start_date.millis(),
        end=end_date.millis(),
    )
    min_ts, max_ts = extent["min"], extent["max"]
    s_ms, e_ms = extent["start"], extent["end"]
    min_str, max_str = _utc_day(min_ts), _utc_day(max_ts)
    s_str, e_str = _utc_day(s_ms), _utc_day(e_ms)

    if s_ms >= e_ms:
        raise ValueError(
            f"Invalid date range: start_date ({s_str}) must be earlier than end_date ({e_str})."
        )
    if s_ms >= max_ts:
        raise ValueError(
            f"Invalid start_date: {s_str} is on/after the most recent {sensor_label} date over this AOI ({max_str})."
        )
    if e_ms <= min_ts:
        raise ValueError(
            f"Invalid end_date: {e_str} is on/before the earliest {sensor_label} date over this AOI ({min_str})."
        )
    # By calendar day: products stamp their first image at a time of day (GEDI
    # monthly rasters at 08:00 UTC), so a start on that same day is not "earlier".
    if s_str < min_str:
        raise ValueError(
            f"Invalid start_date: {s_str} is earlier than the first available {sensor_label} date over this AOI ({min_str})."
        )
    # end_date is exclusive (as in filterDate), so "through the last image day" is
    # that day + 1; compare by calendar day.
    after_last = (_dt.date.fromisoformat(max_str) + _dt.timedelta(days=1)).isoformat()
    if e_str > after_last:
        raise ValueError(
            f"Invalid end_date: {e_str} (exclusive) is later than the day after the most recent {sensor_label} date over this AOI ({max_str})."
        )


def validate_year_order(start_year: int, end_year: int) -> None:
    """Validate that the end year is at least the start year.

    Args:
        start_year: First requested year (inclusive).
        end_year: Last requested year (inclusive).

    Raises:
        ValueError: If end_year is earlier than start_year.
    """
    if end_year < start_year:
        raise ValueError(f"end_year ({end_year}) must be >= start_year ({start_year}).")


def validate_collection_year_range(
    collection_id: str,
    aoi: ee.Geometry,
    start_year: int,
    end_year: int,
    sensor_label: str = "imagery",
) -> None:
    """Validate a year range against an annual (or sparser) collection's image years.

    Compare inclusive calendar years over the AOI. The date-range check instead compares an exclusive end date
    with the newest image's ``system:time_start``, which rejects the last year of an annual product.

    Args:
        collection_id: EE collection asset ID.
        aoi: Area of interest as ee.Geometry used to filter the collection.
        start_year: First requested year (inclusive).
        end_year: Last requested year (inclusive); the full range must lie within the first and last image years,
            with gaps such as ESA CCI's missing 2008-2009 left unchecked.
        sensor_label: Human-readable name used in error messages.

    Returns:
        None.

    Raises:
        ValueError: If end_year < start_year, no images cover the AOI, or the years fall outside the record.
    """
    validate_year_order(start_year, end_year)
    extent = _collection_extent(collection_id, aoi, sensor_label)
    first_year = _utc_datetime(extent["min"]).year
    last_year = _utc_datetime(extent["max"]).year
    if start_year < first_year or end_year > last_year:
        raise ValueError(
            f"Years {start_year}-{end_year} fall outside the {sensor_label} record over "
            f"this AOI ({first_year}-{last_year})."
        )


# --------------------------------------------------------------------------- #
# Clipping                                                                     #
# --------------------------------------------------------------------------- #


def clip_image_to_fc(
    fc: ee.FeatureCollection, image: ee.Image, name_field: str = "site_name"
) -> ee.ImageCollection:
    """Clip a single image to each feature in a FeatureCollection, producing one clipped
    image per feature.

    Args:
        fc: ee.FeatureCollection whose features define the clip geometries.
        image: ee.Image to clip.
        name_field: Feature property to copy as the 'site_name' property on each output image (default 'site_name').

    Returns:
        ee.ImageCollection with one clipped image per feature, each carrying the feature's site_name property.
    """

    def clip_feature(feature: ee.Feature) -> ee.Image:
        feature = ee.Feature(feature)
        return ee.Image(
            image.clip(feature.geometry()).set({"site_name": feature.get(name_field)})
        )

    return ee.ImageCollection(fc.map(clip_feature))


def clip_collection_to_geometry(
    collection: ee.ImageCollection,
    geometry: ee.Geometry,
    mask_outside: bool = True,
) -> ee.ImageCollection:
    """Clip every image in a collection to a geometry, optionally hard-masking pixels
    outside it.

    With ``mask_outside=True`` (default) each image is both clipped to the geometry's
    extent and masked by an AOI mask, so pixels outside an irregular boundary are
    dropped — useful before reductions/exports where bounding-box bleed would skew
    results. With ``mask_outside=False`` images are clipped only. Per-image properties
    (including ``system:time_start``) are preserved.

    Args:
        collection: ee.ImageCollection to clip.
        geometry: ee.Geometry defining the clip boundary (e.g. from vector_file_to_ee_geometry).
        mask_outside: If True (default), additionally mask pixels outside the geometry; if False, clip extent only.

    Returns:
        ee.ImageCollection with each image clipped (and optionally masked) to the geometry.
    """
    if mask_outside:

        def _clip(image: ee.Image) -> ee.Image:
            return _clip_and_mask_image(ee.Image(image), geometry)

    else:

        def _clip(image: ee.Image) -> ee.Image:
            return ee.Image(image).clip(geometry)

    return ee.ImageCollection(collection.map(_clip))


# --------------------------------------------------------------------------- #
# Collection and image inspection                                              #
# --------------------------------------------------------------------------- #


def get_collection_min_max(
    collection: ee.ImageCollection,
    band_name: str,
    scale: int,
    max_pixels: float = DEFAULT_MAX_PIXELS,
) -> tuple[float, float]:
    """Get the approximate global min and max of a band across all images in an
    ee.ImageCollection.

    Args:
        collection: ee.ImageCollection to inspect.
        band_name: Name of the band to reduce.
        scale: Pixel scale in metres for the reduceRegion calls.
        max_pixels: Maximum number of pixels to sample per image (default 1e13).

    Returns:
        tuple of (global_min, global_max) as Python floats.
    """
    min_key = f"{band_name}_min"
    max_key = f"{band_name}_max"

    # Reduce each image to its per-image min/max server-side, then aggregate the
    # extremes across the collection — one round-trip instead of one per image.
    def _img_min_max(image: ee.Image) -> ee.Feature:
        image = ee.Image(image)
        stats = image.select(band_name).reduceRegion(
            reducer=ee.Reducer.minMax(),
            geometry=image.geometry(),
            scale=scale,
            maxPixels=int(max_pixels),
        )
        return ee.Feature(None, {"min": stats.get(min_key), "max": stats.get(max_key)})

    fc = ee.FeatureCollection(collection.map(_img_min_max))
    extremes = cast(
        dict,
        ee.Dictionary(
            {"min": fc.aggregate_min("min"), "max": fc.aggregate_max("max")}
        ).getInfo(),
    )
    return extremes["min"], extremes["max"]


def get_image_min_max(
    image: ee.Image, band_name: str, scale: int, max_pixels: float = DEFAULT_MAX_PIXELS
) -> tuple[float, float]:
    """Get the approximate min and max for a single band of an ee.Image.

    Args:
        image: ee.Image to inspect.
        band_name: Name of the band to reduce.
        scale: Pixel scale in metres for the reduceRegion call.
        max_pixels: Maximum number of pixels to sample (default 1e13).

    Returns:
        tuple of (min_value, max_value) as Python floats. Raises ValueError if no valid statistics are returned.
    """
    stats = (
        image.select(band_name)
        .reduceRegion(
            reducer=ee.Reducer.minMax(),
            geometry=image.geometry(),
            scale=scale,
            maxPixels=max_pixels,
        )
        .getInfo()
    )

    min_key = f"{band_name}_min"
    max_key = f"{band_name}_max"

    if not stats or min_key not in stats or max_key not in stats:
        raise ValueError(f"No valid min/max returned for band '{band_name}'.")

    return stats[min_key], stats[max_key]


# --------------------------------------------------------------------------- #
# Image operations                                                             #
# --------------------------------------------------------------------------- #


def db_to_linear(image: ee.Image) -> ee.Image:
    """Convert backscatter from decibels to linear power (10^(dB/10)).

    Args:
        image: ee.Image of backscatter bands in dB (e.g. VV, VH).

    Returns:
        ee.Image of the same bands in linear power, with band names and system:time_start preserved.
    """
    linear = ee.Image.constant(10).pow(image.divide(10)).rename(image.bandNames())
    return ee.Image(linear.copyProperties(image, ["system:time_start"]))


def linear_to_db(image: ee.Image) -> ee.Image:
    """Convert linear backscatter power to decibels (10 * log10(power)).

    Args:
        image: Image of backscatter bands in linear power.

    Returns:
        Image in dB with band names and system:time_start preserved.
    """
    return ee.Image(
        image.log10().multiply(10).copyProperties(image, ["system:time_start"])
    )


def set_year(image: ee.Image, year: int) -> ee.Image:
    """Set the image year and its 1 January timestamp.

    Args:
        image: Image to tag.
        year: Calendar year to assign.

    Returns:
        Image with year and system:time_start set.
    """
    return ee.Image(
        image.set(
            {"year": year, "system:time_start": ee.Date.fromYMD(year, 1, 1).millis()}
        )
    )


def add_year_month(image: ee.Image) -> ee.Image:
    """Add 'year' and 'month' integer properties to an image derived from its
    system:time_start.

    Args:
        image: ee.Image with a valid system:time_start property.

    Returns:
        ee.Image with 'year' and 'month' properties set from the image's acquisition date.
    """
    date = ee.Date(image.get("system:time_start"))
    return ee.Image(image.set({"year": date.get("year"), "month": date.get("month")}))


def resample_pixel_resolution(image: ee.Image, output_resolution: int) -> ee.Image:
    """Resample an image to a target pixel resolution using mean aggregation for
    downscaling or bilinear interpolation for upscaling.

    Args:
        image: ee.Image to resample.
        output_resolution: Target pixel size in metres.

    Returns:
        ee.Image reprojected to the target resolution, with all original properties preserved.
    """
    projection = image.projection()
    nominal_scale = ee.Number(projection.nominalScale())
    output_scale = ee.Number(output_resolution)

    same_scale = nominal_scale.eq(output_scale)
    is_downscaling = output_scale.gt(nominal_scale)

    downscaled = (
        image.reduceResolution(
            reducer=ee.Reducer.mean(), bestEffort=True, maxPixels=4096
        )
        .reproject(crs=projection.crs(), scale=output_resolution)
        .copyProperties(image, image.propertyNames())
    )

    upscaled = (
        image.resample("bilinear")
        .reproject(crs=projection.crs(), scale=output_resolution)
        .copyProperties(image, image.propertyNames())
    )

    return ee.Image(
        ee.Algorithms.If(
            same_scale,
            image,
            ee.Algorithms.If(is_downscaling, downscaled, upscaled),
        )
    )


def generate_diff_image(
    image_initial: ee.Image,
    image_final: ee.Image,
    bands: list[str] | None = None,
    output_suffix: str | None = None,
) -> ee.Image:
    """Compute the per-pixel, per-band change between two images (final - initial).

    Useful for change products such as the difference in median NDVI between two
    years: pass the earlier composite as image_initial and the later one as
    image_final so positive values denote an increase.

    Args:
        image_initial: Baseline (earlier) ee.Image.
        image_final: Comparison (later) ee.Image; the difference is image_final - image_initial.
        bands: Optional list of band names to select from both images before differencing; if None, both images are differenced as-is and must share the same bands in the same order.
        output_suffix: Optional string appended to each output band name (e.g. '_diff') to mark the result as a difference; if None, band names are preserved.

    Returns:
        ee.Image of the band-wise difference, with bands renamed using output_suffix when provided.
    """
    if bands is not None:
        image_initial = image_initial.select(bands)
        image_final = image_final.select(bands)

    diff = image_final.subtract(image_initial)

    if output_suffix is not None:
        renamed = diff.bandNames().map(lambda name: ee.String(name).cat(output_suffix))
        diff = diff.rename(renamed)

    return diff


# --------------------------------------------------------------------------- #
# Collection operations                                                        #
# --------------------------------------------------------------------------- #


def join_collections(
    col_1: ee.ImageCollection,
    col_2: ee.ImageCollection,
    bands_1: list[str],
    bands_2: list[str],
    renamed_bands_1: list[str] | None = None,
    renamed_bands_2: list[str] | None = None,
    join_property: str = "year",
    copy_properties_from: str = "col_1",
) -> ee.ImageCollection:
    """Join two image collections on a shared property and stack selected bands into a
    single collection.

    Args:
        col_1: Primary ee.ImageCollection.
        col_2: Secondary ee.ImageCollection to join.
        bands_1: List of band names to select from col_1 images.
        bands_2: List of band names to select from col_2 images.
        renamed_bands_1: Optional output band names for col_1 bands; defaults to bands_1.
        renamed_bands_2: Optional output band names for col_2 bands; defaults to bands_2.
        join_property: Image property used as the join key (default 'year').
        copy_properties_from: Which collection's properties to copy onto merged images; 'col_1' or 'col_2' (default 'col_1').

    Returns:
        ee.ImageCollection of merged images, each containing bands from both collections.
    """
    if renamed_bands_1 is None:
        renamed_bands_1 = bands_1
    if renamed_bands_2 is None:
        renamed_bands_2 = bands_2

    join_filter = ee.Filter.equals(leftField=join_property, rightField=join_property)
    joined = ee.Join.inner().apply(
        primary=col_1, secondary=col_2, condition=join_filter
    )

    def _merge_pair(feature: ee.Feature) -> ee.Image:
        feature = ee.Feature(feature)
        img_1 = ee.Image(feature.get("primary")).select(bands_1, renamed_bands_1)
        img_2 = ee.Image(feature.get("secondary")).select(bands_2, renamed_bands_2)
        source_img = (
            ee.Image(feature.get("secondary"))
            if copy_properties_from == "col_2"
            else ee.Image(feature.get("primary"))
        )
        merged = img_1.addBands(img_2)
        return merged.copyProperties(source_img, source_img.propertyNames()).set(
            join_property, ee.Image(feature.get("primary")).get(join_property)
        )

    return ee.ImageCollection(joined.map(_merge_pair))


def temporal_reducer(
    collection: ee.ImageCollection,
    percentiles: list[int] | None = None,
) -> ee.Image:
    """Reduce an ImageCollection over time to mean, percentiles, and stdDev bands per
    pixel.

    Args:
        collection: ee.ImageCollection to reduce.
        percentiles: List of percentile values to compute (default [10, 90]).

    Returns:
        ee.Image with one output band per reducer output (e.g. band_mean, band_p10, band_p90, band_stdDev).
    """
    if percentiles is None:
        percentiles = [10, 90]
    reducer = (
        ee.Reducer.mean()
        .combine(reducer2=ee.Reducer.percentile(percentiles), sharedInputs=True)
        .combine(reducer2=ee.Reducer.stdDev(), sharedInputs=True)
    )
    return collection.reduce(reducer)
