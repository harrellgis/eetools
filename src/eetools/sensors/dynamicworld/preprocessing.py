import ee

from eetools.constants import DW_CLASSES, DW_COLLECTION
from eetools.sensors.dynamicworld.masking import mask_to_cover_types
from eetools.utils import validate_collection_date_range


def validate_dynamic_world_date_range(
    aoi: ee.Geometry, start_date: ee.Date, end_date: ee.Date
) -> None:
    """Validate that the requested date window overlaps available Dynamic World imagery
    over the AOI.

    Args:
        aoi: Area of interest as ee.Geometry.
        start_date: Requested start date as ee.Date.
        end_date: Requested end date as ee.Date.

    Returns:
        None. Raises ValueError if the date range falls outside the available Dynamic World data extent.
    """
    validate_collection_date_range(
        collection_id=DW_COLLECTION,
        aoi=aoi,
        start_date=start_date,
        end_date=end_date,
        sensor_label="Dynamic World imagery",
    )


def get_dynamic_world_collection(
    aoi: ee.Geometry,
    start_date: ee.Date,
    end_date: ee.Date,
    cover_types: list[int] | None = None,
    *,
    validate: bool = True,
) -> ee.ImageCollection:
    """Build a Dynamic World land-cover collection over the AOI.

    The per-image ``label`` band is unstable; composite the probability bands (e.g.
    ``.mean()``) for stable land cover.

    Args:
        aoi: Area of interest as ee.Geometry.
        start_date: Collection start date as ee.Date.
        end_date: Collection end date as ee.Date.
        cover_types: Non-empty list of class codes (see DW_CLASSES); pixels whose label is not listed are masked in all bands. None keeps all classes.
        validate: Check the date range against available imagery with Earth Engine requests.

    Returns:
        Dynamic World images filtered by AOI and date and optionally masked by cover type.

    Raises:
        ValueError: If cover_types is empty or invalid, or if validate is True and the dates fall outside the record.
    """
    if cover_types is not None:
        if len(cover_types) == 0:
            raise ValueError(
                "cover_types must be a non-empty list of class integers (0-8), or "
                "None to keep all classes."
            )
        invalid = sorted({c for c in cover_types if c not in DW_CLASSES})
        if invalid:
            raise ValueError(
                f"cover_types contains invalid Dynamic World class codes {invalid}; "
                f"valid codes are {sorted(DW_CLASSES)}."
            )

    if validate:
        validate_dynamic_world_date_range(aoi, start_date, end_date)

    col = (
        ee.ImageCollection(DW_COLLECTION)
        .filterBounds(aoi)
        .filterDate(start_date, end_date)
    )
    if cover_types is not None:
        col = col.map(lambda img: mask_to_cover_types(img, cover_types))
    return col
