import ee

from eetools.constants import (
    SM2RAIN_CLIMATOLOGY_IMAGE,
    SM2RAIN_MONTH_BANDS,
    SM2RAIN_PRECIP_BAND,
)


def get_sm2rain_climatology(months: list[int] | None = None) -> ee.ImageCollection:
    """Build the OpenLandMap SM2RAIN 1 km monthly precipitation climatology for 2007–2018.
    Split the source's jan–dec bands without date filtering or validation.

    Args:
        months: Calendar months (1–12) in output order, or None for all twelve.

    Returns:
        One 'precipitation' image (mean mm/month) per month, with 'month' (1–12) and 'month_name' (e.g. 'jan') instead of system:time_start.

    Raises:
        ValueError: If any month is outside 1–12.
    """
    months = list(range(1, 13)) if months is None else months
    invalid = [m for m in months if not 1 <= m <= 12]
    if invalid:
        raise ValueError(f"months must be integers 1-12; got invalid values {invalid}.")

    climatology = ee.Image(SM2RAIN_CLIMATOLOGY_IMAGE)
    images = []
    for month in months:
        month_band = SM2RAIN_MONTH_BANDS[month - 1]
        images.append(
            climatology.select([month_band])
            .rename(SM2RAIN_PRECIP_BAND)
            .set({"month": month, "month_name": month_band})
        )
    return ee.ImageCollection(images)
