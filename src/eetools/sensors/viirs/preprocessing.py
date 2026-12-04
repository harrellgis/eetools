from collections.abc import Sequence

import ee

from eetools.constants import (
    VIIRS_BURN_DATE_BAND,
    VIIRS_BURNED_AREA_BANDS,
    VIIRS_BURNED_AREA_COLLECTION,
    VIIRS_NTL_BANDS,
    VIIRS_NTL_COLLECTION,
    VIIRS_NTL_MAX_QUALITY_FLAG,
    VIIRS_PHENOLOGY_BAND_MAP,
    VIIRS_PHENOLOGY_BASE_YEAR,
    VIIRS_PHENOLOGY_COLLECTION,
    VIIRS_PHENOLOGY_CYCLE_BAND,
    VIIRS_PHENOLOGY_DAYS_PER_YEAR,
    VIIRS_PHENOLOGY_DEFAULT_BANDS,
    VIIRS_PHENOLOGY_FILL,
    VIIRS_PHENOLOGY_MID_GREENUP_BANDS,
)
from eetools.sensors.modis.masking import add_modis_burned_band
from eetools.sensors.viirs.masking import mask_viirs_ntl_qa
from eetools.utils import (
    set_year,
    validate_collection_date_range,
    validate_collection_year_range,
)


def _vnp22q2_offset(year: int) -> int:
    """Raw VNP22Q2 date value minus this offset is the product-year day-of-year."""
    return VIIRS_PHENOLOGY_DAYS_PER_YEAR * (year - VIIRS_PHENOLOGY_BASE_YEAR)


def _vnp22q2_year(image: ee.Image, year: int, bands: list[str]) -> ee.Image:
    """Convert the requested phenology bands for one product year."""
    offset = _vnp22q2_offset(year)
    parts = []
    for band in bands:
        if band == VIIRS_PHENOLOGY_CYCLE_BAND:
            source = (
                image.select(VIIRS_PHENOLOGY_MID_GREENUP_BANDS)
                .lt(VIIRS_PHENOLOGY_FILL)
                .unmask(0)
                .reduce(ee.Reducer.sum())
                .toUint8()
            )
        else:
            date = image.select(VIIRS_PHENOLOGY_BAND_MAP[band])
            source = (
                date.updateMask(date.lt(VIIRS_PHENOLOGY_FILL))
                .subtract(offset)
                .toInt16()
            )
        parts.append(source)
    return set_year(ee.Image.cat(parts).rename(bands), year)


def validate_viirs_ntl_date_range(
    aoi: ee.Geometry, start_date: ee.Date, end_date: ee.Date
) -> None:
    """Validate that the requested date window overlaps available VIIRS VNP46A2
    nighttime-lights imagery over the AOI.

    Args:
        aoi: Area of interest as ee.Geometry.
        start_date: Requested start date as ee.Date.
        end_date: Requested end date as ee.Date.

    Returns:
        None. Raises ValueError if the date range falls outside the available VNP46A2 data extent.
    """
    validate_collection_date_range(
        collection_id=VIIRS_NTL_COLLECTION,
        aoi=aoi,
        start_date=start_date,
        end_date=end_date,
        sensor_label="VIIRS VNP46A2 nighttime lights",
    )


def get_viirs_ntl_collection(
    aoi: ee.Geometry,
    start_date: str | ee.Date,
    end_date: str | ee.Date,
    apply_qa_mask: bool = True,
    max_quality_flag: int = VIIRS_NTL_MAX_QUALITY_FLAG,
    mask_snow: bool = True,
) -> ee.ImageCollection:
    """Build a NASA Black Marble VIIRS VNP46A2 v002 daily ~500 m nighttime-lights
    collection for the AOI and date range.

    Args:
        aoi: Area of interest as ee.Geometry.
        start_date: Collection start date as a string (e.g. '2020-01-01') or ee.Date.
        end_date: Collection end date as a string or ee.Date.
        apply_qa_mask: If True, masks DNB_BRDF_Corrected_NTL to high-quality, snow-free retrievals; the gap-filled band is never masked (default True).
        max_quality_flag: Highest Mandatory_Quality_Flag kept when masking: 0 persistent, 1 ephemeral (default 1).
        mask_snow: If True and apply_qa_mask is True, also masks snow/ice pixels (default True).

    Returns:
        ee.ImageCollection of daily VNP46A2 images with the VIIRS_NTL_BANDS: DNB_BRDF_Corrected_NTL and Gap_Filled_DNB_BRDF_Corrected_NTL radiance (nW/cm^2/sr), Latest_High_Quality_Retrieval (age in days of the gap-fill source), and the quality/snow/cloud flags. Raises ValueError if the date range falls outside the available VNP46A2 data.
    """
    start = ee.Date(start_date)
    end = ee.Date(end_date)

    validate_viirs_ntl_date_range(aoi, start, end)

    col = (
        ee.ImageCollection(VIIRS_NTL_COLLECTION)
        .filterDate(start, end)
        .filterBounds(aoi)
        .select(VIIRS_NTL_BANDS)
    )

    if apply_qa_mask:
        col = col.map(lambda img: mask_viirs_ntl_qa(img, max_quality_flag, mask_snow))

    return col


def get_viirs_burned_area_collection(
    aoi: ee.Geometry, start_date: str | ee.Date, end_date: str | ee.Date
) -> ee.ImageCollection:
    """Build a monthly VIIRS VNP64A1 burned-area collection at 500 m.

    The burned band matches MODIS MCD64A1 so callers can switch products per year.

    Args:
        aoi: Area of interest.
        start_date: Inclusive start date as an ISO date string or ee.Date.
        end_date: Exclusive end date as an ISO date string or ee.Date.

    Returns:
        Monthly images with a uint8 burned band (1 burned, 0 unburned, masked outside valid land).

    Raises:
        ValueError: If the date range falls outside available VNP64A1 imagery.
    """
    start, end = ee.Date(start_date), ee.Date(end_date)
    validate_collection_date_range(
        collection_id=VIIRS_BURNED_AREA_COLLECTION,
        aoi=aoi,
        start_date=start,
        end_date=end,
        sensor_label="VIIRS VNP64A1 burned area",
    )
    return (
        ee.ImageCollection(VIIRS_BURNED_AREA_COLLECTION)
        .filterDate(start, end)
        .filterBounds(aoi)
        .select(VIIRS_BURNED_AREA_BANDS)
        .map(
            lambda img: add_modis_burned_band(img, burn_date_band=VIIRS_BURN_DATE_BAND)
        )
    )


def get_vnp22q2(
    aoi: ee.Geometry,
    start_year: int,
    end_year: int,
    bands: Sequence[str] | None = None,
) -> ee.ImageCollection:
    """Load annual VIIRS VNP22Q2 phenology at 500 m with MCD12Q2 band names.

    Cycles are calendar-year data cycles, not MCD12Q2's peak-year cycles, so numbering can differ
    in bimodal regions. NumCycles counts data cycles with a valid MidGreenup (capped at 2).
    Curvature-based dates differ from MCD12Q2's amplitude thresholds by days.

    Args:
        aoi: Region used for bounds filtering and year-range validation.
        start_year: First product year, inclusive.
        end_year: Last product year, inclusive.
        bands: Requested MCD12Q2 names from VIIRS_PHENOLOGY_DEFAULT_BANDS (all by default).

    Returns:
        One image per year with year and January 1 timestamp, uint8 NumCycles and int16 product-year day-of-year (January 1 = 1), retaining dates in adjacent years.

    Raises:
        ValueError: If bands is empty or unsupported, or the year range is invalid.
    """
    band_list = list(VIIRS_PHENOLOGY_DEFAULT_BANDS if bands is None else bands)
    if not band_list:
        raise ValueError("bands must name at least one band.")
    if unknown := sorted(set(band_list).difference(VIIRS_PHENOLOGY_DEFAULT_BANDS)):
        raise ValueError(f"Unsupported VNP22Q2 bands: {', '.join(unknown)}.")
    validate_collection_year_range(
        VIIRS_PHENOLOGY_COLLECTION, aoi, start_year, end_year, "VIIRS VNP22Q2 phenology"
    )
    source = ee.ImageCollection(VIIRS_PHENOLOGY_COLLECTION).filterBounds(aoi)
    images = [
        _vnp22q2_year(
            ee.Image(source.filterDate(f"{year}-01-01", f"{year + 1}-01-01").first()),
            year,
            band_list,
        )
        for year in range(start_year, end_year + 1)
    ]
    return ee.ImageCollection(images)
