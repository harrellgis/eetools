"""FIRMS active-fire detections and per-region annual counts."""

from typing import Literal

import ee

from eetools.constants import (
    FIRMS_BANDS,
    FIRMS_COLLECTION,
    FIRMS_CONFIDENCE_BAND,
    FIRMS_DEFAULT_MIN_CONFIDENCE,
    FIRMS_FIRE_BAND,
    FIRMS_NOAA20_BANDS,
    FIRMS_NOAA20_COLLECTION,
    FIRMS_NOAA20_DEFAULT_MIN_CONFIDENCE,
    FIRMS_NOAA20_DETECTION_BAND,
    REGION_BOUNDS_MAX_ERROR_M,
)
from eetools.utils import validate_collection_date_range, validate_year_order
from eetools.zonal import annual_region_table


def add_fire_band(
    image: ee.Image,
    min_confidence: float = FIRMS_DEFAULT_MIN_CONFIDENCE,
    *,
    mask_band: str | None = None,
) -> ee.Image:
    """Add a 0/1 ``fire`` band: 1 where a detection has confidence >= min_confidence.

    Args:
        image: FIRMS ee.Image with the ``confidence`` band.
        min_confidence: Minimum confidence in source units (default 30% for MODIS).
        mask_band: Optional band whose mask identifies detections.

    Returns:
        Image with the original bands and properties plus the uint8 ``fire`` flag.
    """
    image = ee.Image(image)
    fire = (
        image.select(FIRMS_CONFIDENCE_BAND)
        .gte(min_confidence)
        .rename(FIRMS_FIRE_BAND)
        .toUint8()
    )
    if mask_band is not None:
        fire = fire.updateMask(image.select(mask_band).mask())
    return ee.Image(image.addBands(fire).copyProperties(image, image.propertyNames()))


def get_firms(
    aoi: ee.Geometry,
    start_date: str | ee.Date,
    end_date: str | ee.Date,
    min_confidence: float | None = None,
    source: Literal["modis", "noaa20"] = "modis",
) -> ee.ImageCollection:
    """Build a daily FIRMS active-fire collection with a ``fire`` flag.

    ``fire`` is masked where nothing was detected, so sum it over time (after ``unmask(0)``
    if a full grid is needed) to get fire pixel-days.

    Args:
        aoi: Area of interest.
        start_date: Start date (inclusive).
        end_date: End date (exclusive).
        min_confidence: MODIS confidence in [0, 100] or NOAA-20 in [0, 2]; None uses 30 or 1, respectively.
        source: MODIS at 1 km or NOAA-20 VIIRS at 375 m.

    Returns:
        Daily images with brightness temperature, confidence and a masked 0/1 ``fire`` band.

    Raises:
        ValueError: If the source is unknown, confidence is out of range, or dates fall outside the record.
    """
    mask_band = None
    if source == "modis":
        collection_id, bands = FIRMS_COLLECTION, FIRMS_BANDS
        default_confidence, max_confidence = FIRMS_DEFAULT_MIN_CONFIDENCE, 100
    elif source == "noaa20":
        collection_id, bands = FIRMS_NOAA20_COLLECTION, FIRMS_NOAA20_BANDS
        default_confidence, max_confidence = FIRMS_NOAA20_DEFAULT_MIN_CONFIDENCE, 2
        mask_band = FIRMS_NOAA20_DETECTION_BAND
    else:
        raise ValueError(f"Unknown FIRMS source: {source!r}.")
    threshold = default_confidence if min_confidence is None else min_confidence
    if not 0 <= threshold <= max_confidence:
        raise ValueError(
            f"min_confidence must be in [0, {max_confidence}], got {threshold}."
        )
    start, end = ee.Date(start_date), ee.Date(end_date)
    validate_collection_date_range(
        collection_id=collection_id,
        aoi=aoi,
        start_date=start,
        end_date=end,
        sensor_label="FIRMS active fire",
    )
    return (
        ee.ImageCollection(collection_id)
        .filterDate(start, end)
        .filterBounds(aoi)
        .select(bands)
        .map(lambda image: add_fire_band(image, threshold, mask_band=mask_band))
    )


def firms_counts(
    regions: ee.FeatureCollection,
    start_year: int,
    end_year: int,
    *,
    scale: float,
    id_property: str = "site_id",
    min_confidence: float | None = None,
    source: Literal["modis", "noaa20"] = "modis",
) -> ee.FeatureCollection:
    """Count active-fire pixel-days per region and calendar year.

    An unweighted regional sum counts each detection whose pixel centre lies inside the
    region. NOAA-20 counts at 375 m are not comparable with MODIS counts at 1 km.

    Args:
        regions: Polygons to count over; buffer small regions that may hold no pixel centre.
        start_year: First year (inclusive).
        end_year: Last year (inclusive).
        scale: Reduction scale in metres (native: ``FIRMS_NATIVE_SCALE_M`` or ``FIRMS_NOAA20_NATIVE_SCALE_M``).
        id_property: Region property written as ``region_id``.
        min_confidence: Minimum confidence in source units; None uses the source default.
        source: MODIS or NOAA-20 VIIRS.

    Returns:
        Geometry-free rows with ``region_id``, ``year`` and ``fire_count`` (zero when none).

    Raises:
        ValueError: If years are reversed or outside the record, scale is nonpositive, or source or confidence is invalid.
    """
    validate_year_order(start_year, end_year)
    if scale <= 0:
        raise ValueError(f"scale must be positive, got {scale}.")
    regions = ee.FeatureCollection(regions)
    fires = get_firms(
        regions.geometry(REGION_BOUNDS_MAX_ERROR_M).bounds(REGION_BOUNDS_MAX_ERROR_M),
        f"{start_year}-01-01",
        f"{end_year + 1}-01-01",
        min_confidence,
        source=source,
    ).select(FIRMS_FIRE_BAND)

    def image_for_year(year: int) -> ee.Image:
        return (
            fires.filterDate(f"{year}-01-01", f"{year + 1}-01-01")
            .sum()
            .unmask(0, False)
            .rename(FIRMS_FIRE_BAND)
        )

    return annual_region_table(
        image_for_year,
        regions,
        start_year,
        end_year,
        reducer=ee.Reducer.sum().unweighted(),
        scale=scale,
        value_name="fire_count",
        id_property=id_property,
    )
