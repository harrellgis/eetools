import ee

from eetools.constants import DSWX_WTR_BAND


def mask_invalid_classes(
    image: ee.Image,
    valid_max: int,
    wtr_band: str = DSWX_WTR_BAND,
) -> ee.Image:
    """Mask DSWx pixels whose water class is at or above the product's first invalid code.

    Args:
        image: DSWx source with the water classification band.
        valid_max: First invalid code: DSWX_HLS_VALID_MAX (252 snow, then 253 cloud and 254 ocean) for HLS,
            or DSWX_S1_VALID_MAX (250 HAND, then 251 layover-shadow and 254 ocean) for S1.
        wtr_band: Water classification band name, default DSWX_WTR_BAND.

    Returns:
        All bands masked at invalid pixels, with image properties preserved.
    """
    valid = image.select(wtr_band).lt(valid_max)
    return image.updateMask(valid)
