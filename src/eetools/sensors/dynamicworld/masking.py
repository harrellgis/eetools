import ee

from eetools.constants import DW_LABEL_BAND


def mask_to_cover_types(
    image: ee.Image,
    cover_types: list[int],
    label_band: str = DW_LABEL_BAND,
) -> ee.Image:
    """Keep only pixels with the requested Dynamic World land-cover classes.

    Args:
        image: Dynamic World source with the label and probability bands.
        cover_types: Nonempty class codes 0–8 (e.g. [0, 3] for water and flooded vegetation); see constants.DW_CLASSES.
        label_band: Argmax class label band name, default DW_LABEL_BAND.

    Returns:
        All bands masked outside the selected classes, with image properties preserved.

    Raises:
        ValueError: If cover_types is empty.
    """
    types = list(cover_types)
    if not types:
        raise ValueError(
            "cover_types must be a non-empty list of Dynamic World class integers (0-8)."
        )
    keep = image.select(label_band).remap(types, [1] * len(types), 0)
    return image.updateMask(keep)
