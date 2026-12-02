import ee

from eetools.constants import (
    ESA_BAND,
    ESA_CLASS_MAP,
    ESA_WC_COLLECTION,
    ESA_WC_WATER_CLASS,
)


def get_land_cover(
    aoi: ee.Geometry | None = None, *, pin_projection: bool = False
) -> ee.Image:
    """Load ESA WorldCover categorical classes. For a binary mask, use get_esa_land_mask().

    Args:
        aoi: Boundary to clip to, or None for the full extent.
        pin_projection: Pin the mosaic to the first image's native 10 m projection before reduceResolution.

    Returns:
        The 'Map' band renamed to 'land_cover', with codes 10–100 defined in ESA_CLASS_MAP.
    """
    collection = ee.ImageCollection(ESA_WC_COLLECTION)
    land_cover = collection.mosaic().select([ESA_BAND], ["land_cover"])
    if pin_projection:
        land_cover = land_cover.setDefaultProjection(
            collection.first().select(ESA_BAND).projection()
        )
    if aoi is not None:
        land_cover = land_cover.clip(aoi)
    return land_cover


def get_esa_land_mask() -> ee.Image:
    """Create a binary land mask from the ESA WorldCover classification, excluding built-up areas and water.

    Args:
        None.

    Returns:
        ee.Image with a single 'land_mask' band where 1 = land (excludes class 50 built-up and class 80 water).
    """
    esa_wc = ee.ImageCollection(ESA_WC_COLLECTION).mosaic().select(ESA_BAND)
    land_mask = (
        esa_wc.neq(ESA_CLASS_MAP["built_up"])
        .And(esa_wc.neq(ESA_WC_WATER_CLASS))
        .rename("land_mask")
    )
    return land_mask


def apply_land_mask(image: ee.Image) -> ee.Image:
    """Apply the ESA WorldCover land mask to an image, preserving all image properties.

    Args:
        image: ee.Image to mask.

    Returns:
        ee.Image with built-up and water pixels masked out and all original properties preserved.
    """
    image = ee.Image(image)
    land_mask = get_esa_land_mask()
    return image.updateMask(land_mask).copyProperties(image, image.propertyNames())
