import ee

from eetools.constants import PNV_BIOME_BAND, PNV_BIOME_IMAGE


def get_pnv_biome(aoi: ee.Geometry | None = None) -> ee.Image:
    """Load the OpenLandMap potential natural vegetation (PNV) biome map (~1 km).
    Use this reference ecosystem map with RESOLVE 'ECO_ID' as a class proxy outside VECEA coverage.

    Args:
        aoi: Boundary to clip to, or None for the full extent.

    Returns:
        Integer 'pnv_biome' with 'biome_type_class_values' and 'biome_type_class_names' properties.
    """
    image = ee.Image(PNV_BIOME_IMAGE).select([PNV_BIOME_BAND], ["pnv_biome"])
    if aoi is not None:
        image = image.clip(aoi)
    return image
