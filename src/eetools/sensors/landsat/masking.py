import ee

from eetools.constants import (
    L8_BAND_MAP,
    L8_CLOUD_FILTER,
    L8_SR_COLLECTION,
    LANDSAT_C2_CLOUD_FILTER,
)
from eetools.sensors import masking as _masking
from eetools.sensors.masking import apply_water_mask as apply_water_mask

apply_cld_shdw_mask = _masking.apply_cloud_mask
build_landsat_non_water_mask = _masking.build_non_water_mask


def build_l8_non_water_mask(
    l8_collection: ee.ImageCollection,
    mndwi_thresh: float = 0.1,
    ndvi_thresh: float = 0.2,
    nir_thresh: float = 0.15,
) -> ee.Image:
    """Landsat 8 :func:`eetools.sensors.masking.build_non_water_mask` (NIR from ``L8_BAND_MAP``).

    Args:
        l8_collection: ee.ImageCollection with MNDWI, NDVI and the NIR band computed.
        mndwi_thresh: MNDWI above which a pixel is water.
        ndvi_thresh: NDVI below which a pixel is water.
        nir_thresh: NIR reflectance below which a pixel is water.

    Returns:
        ee.Image with a single 'non_water' band (1 = land, 0 = water).
    """
    return _masking.build_non_water_mask(
        l8_collection, L8_BAND_MAP["nir"], mndwi_thresh, ndvi_thresh, nir_thresh
    )


def get_l8_sr_cld_col(
    aoi: ee.Geometry, start_date: ee.Date, end_date: ee.Date
) -> ee.ImageCollection:
    """Filter the Landsat 8 SR collection to the AOI, date range, and cloud-cover
    threshold.

    Args:
        aoi: Area of interest as ee.Geometry.
        start_date: Collection start date as ee.Date.
        end_date: Collection end date as ee.Date.

    Returns:
        ee.ImageCollection of Landsat 8 SR images passing the CLOUD_COVER filter.
    """
    return (
        ee.ImageCollection(L8_SR_COLLECTION)
        .filterBounds(aoi)
        .filterDate(start_date, end_date)
        .filter(ee.Filter.lte("CLOUD_COVER", L8_CLOUD_FILTER))
    )


def add_cld_shdw_mask(image: ee.Image) -> ee.Image:
    """Add a 'cloudmask' band derived from Landsat 8 C2 L2 QA_PIXEL and QA_RADSAT bands.

    Args:
        image: Landsat 8 C2 L2 ee.Image with QA_PIXEL and QA_RADSAT bands present.

    Returns:
        ee.Image with an additional 'cloudmask' band where 1 = cloud, shadow, cirrus, or saturated pixel (QA_PIXEL bits 0-4 and QA_RADSAT).
    """
    qa_pixel = image.select("QA_PIXEL")
    qa_mask = qa_pixel.bitwiseAnd(int("11111", 2)).neq(0)
    rad_sat_mask = image.select("QA_RADSAT").neq(0)
    cloudmask = qa_mask.Or(rad_sat_mask).rename("cloudmask")
    return image.addBands(cloudmask)


def build_cloudfree_l8sr_col(
    aoi: ee.Geometry, start_date: ee.Date, end_date: ee.Date
) -> ee.ImageCollection:
    """Build a Landsat 8 SR collection with cloud and shadow masking fully applied.

    Args:
        aoi: Area of interest as ee.Geometry.
        start_date: Collection start date as ee.Date.
        end_date: Collection end date as ee.Date.

    Returns:
        ee.ImageCollection of cloud- and shadow-masked Landsat 8 SR images.
    """
    return (
        get_l8_sr_cld_col(aoi, start_date, end_date)
        .map(add_cld_shdw_mask)
        .map(apply_cld_shdw_mask)
    )


def build_cloudfree_landsat_col(
    aoi: ee.Geometry,
    start_date: ee.Date,
    end_date: ee.Date,
    collection_id: str,
    cloud_filter: int = LANDSAT_C2_CLOUD_FILTER,
) -> ee.ImageCollection:
    """Build any Landsat C2 L2 SR collection with cloud and shadow masking applied.

    Generic over the four Landsat C2 L2 collections (L5 TM, L7 ETM+, L8/L9 OLI), which
    share the same QA_PIXEL/QA_RADSAT cloud-mask logic; only the collection ID differs.
    Filters to the AOI, date range, and CLOUD_COVER threshold, then applies the shared
    cloud/shadow mask.

    Args:
        aoi: Area of interest as ee.Geometry.
        start_date: Collection start date as ee.Date.
        end_date: Collection end date as ee.Date.
        collection_id: Landsat C2 L2 collection asset ID (e.g. LANDSAT/LT05/C02/T1_L2).
        cloud_filter: Maximum CLOUD_COVER percentage per image (default LANDSAT_C2_CLOUD_FILTER).

    Returns:
        ee.ImageCollection of cloud- and shadow-masked Landsat SR images.
    """
    return (
        ee.ImageCollection(collection_id)
        .filterBounds(aoi)
        .filterDate(start_date, end_date)
        .filter(ee.Filter.lte("CLOUD_COVER", cloud_filter))
        .map(add_cld_shdw_mask)
        .map(apply_cld_shdw_mask)
    )
