import ee

from eetools.constants import (
    DSWX_HLS_COLLECTION,
    DSWX_HLS_VALID_MAX,
    DSWX_S1_COLLECTION,
    DSWX_S1_VALID_MAX,
)
from eetools.sensors.dswx.masking import mask_invalid_classes
from eetools.utils import validate_collection_date_range


def _get_dswx_collection(
    collection_id: str,
    aoi: ee.Geometry,
    start_date: ee.Date,
    end_date: ee.Date,
    valid_max: int | None,
) -> ee.ImageCollection:
    """Filter a DSWx collection; mask WTR codes >= ``valid_max`` unless it is None."""
    collection = (
        ee.ImageCollection(collection_id)
        .filterBounds(aoi)
        .filterDate(start_date, end_date)
    )
    if valid_max is not None:
        collection = collection.map(lambda img: mask_invalid_classes(img, valid_max))
    return collection


def validate_dswx_hls_date_range(
    aoi: ee.Geometry, start_date: ee.Date, end_date: ee.Date
) -> None:
    """Validate that the requested date window overlaps available OPERA DSWx-HLS imagery
    over the AOI.

    Args:
        aoi: Area of interest as ee.Geometry.
        start_date: Requested start date as ee.Date.
        end_date: Requested end date as ee.Date.

    Returns:
        None. Raises ValueError if the date range falls outside the available DSWx-HLS data extent (validated observations from April 2023).
    """
    validate_collection_date_range(
        collection_id=DSWX_HLS_COLLECTION,
        aoi=aoi,
        start_date=start_date,
        end_date=end_date,
        sensor_label="OPERA DSWx-HLS imagery",
    )


def validate_dswx_s1_date_range(
    aoi: ee.Geometry, start_date: ee.Date, end_date: ee.Date
) -> None:
    """Validate that the requested date window overlaps available OPERA DSWx-S1 imagery
    over the AOI.

    Args:
        aoi: Area of interest as ee.Geometry.
        start_date: Requested start date as ee.Date.
        end_date: Requested end date as ee.Date.

    Returns:
        None. Raises ValueError if the date range falls outside the available DSWx-S1 data extent (forward production from September 2024).
    """
    validate_collection_date_range(
        collection_id=DSWX_S1_COLLECTION,
        aoi=aoi,
        start_date=start_date,
        end_date=end_date,
        sensor_label="OPERA DSWx-S1 imagery",
    )


def get_dswx_hls_collection(
    aoi: ee.Geometry,
    start_date: ee.Date,
    end_date: ee.Date,
    mask_invalid: bool = True,
) -> ee.ImageCollection:
    """Build an OPERA DSWx-HLS (optical) surface-water collection over the AOI.

    The catalog composites this pre-classified product with ee.Reducer.mode(). No spectral indices are calculated.
    Clouds and snow limit optical coverage. Use get_dswx_s1_collection for all-weather coverage.

    Args:
        aoi: Area of interest as ee.Geometry.
        start_date: Collection start date as ee.Date.
        end_date: Collection end date as ee.Date.
        mask_invalid: If True (default), mask WTR codes >= DSWX_HLS_VALID_MAX (252) across all bands for compositing.
            Includes snow (252), cloud (253), and ocean (254).

    Returns:
        DSWx-HLS images filtered by AOI and dates, with primary band WTR_Water_classification and binary water band BWTR_Binary_water.
    """
    validate_dswx_hls_date_range(aoi, start_date, end_date)
    return _get_dswx_collection(
        DSWX_HLS_COLLECTION,
        aoi,
        start_date,
        end_date,
        DSWX_HLS_VALID_MAX if mask_invalid else None,
    )


def get_dswx_s1_collection(
    aoi: ee.Geometry,
    start_date: ee.Date,
    end_date: ee.Date,
    mask_invalid: bool = True,
) -> ee.ImageCollection:
    """Build an OPERA DSWx-S1 (radar) surface-water collection over the AOI.

    Radar maps water through clouds and in darkness for flood and storm mapping, with an inland open-water minimum of roughly 3 ha and 200 m width.
    The catalog composites this pre-classified product with ee.Reducer.max(). No spectral indices are calculated.

    Args:
        aoi: Area of interest as ee.Geometry.
        start_date: Collection start date as ee.Date.
        end_date: Collection end date as ee.Date.
        mask_invalid: If True (default), mask WTR codes >= DSWX_S1_VALID_MAX (250) across all bands for compositing.
            Includes HAND (250), layover/shadow (251), and ocean (254). The HLS threshold is 252.

    Returns:
        ee.ImageCollection of DSWx-S1 images filtered to the AOI and date range, with invalid mask classes removed when mask_invalid is True.
    """
    validate_dswx_s1_date_range(aoi, start_date, end_date)
    return _get_dswx_collection(
        DSWX_S1_COLLECTION,
        aoi,
        start_date,
        end_date,
        DSWX_S1_VALID_MAX if mask_invalid else None,
    )
