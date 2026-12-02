from typing import Literal

import ee

from eetools.constants import (
    ISDA_CARBON_COLLECTION,
    ISDA_CARBON_TOPSOIL_BAND,
    ISDA_CLAY_IMAGE,
    ISDA_SAND_IMAGE,
    ISDA_TEXTURE_IMAGE,
)


def get_soil_texture(
    aoi: ee.Geometry | None = None,
    depth: Literal["0_20", "20_50"] = "0_20",
) -> ee.Image:
    """Load iSDAsoil texture class, sand and clay for one depth.

    Args:
        aoi: Boundary to clip to, or None for the full extent.
        depth: Depth interval in centimetres, '0_20' (default) or '20_50'.

    Returns:
        'texture_class' (USDA code), 'sand' and 'clay' (untransformed integer percentages), in the native 30 m projection.

    Raises:
        ValueError: If depth is not '0_20' or '20_50'.
    """
    if depth not in ("0_20", "20_50"):
        raise ValueError("depth must be '0_20' or '20_50'.")
    texture = ee.Image(ISDA_TEXTURE_IMAGE).select(
        [f"texture_{depth}"], ["texture_class"]
    )
    sand = ee.Image(ISDA_SAND_IMAGE).select([f"mean_{depth}"], ["sand"])
    clay = ee.Image(ISDA_CLAY_IMAGE).select([f"mean_{depth}"], ["clay"])
    image = texture.addBands(sand.toFloat()).addBands(clay.toFloat())
    if aoi is not None:
        image = image.clip(aoi)
    return image


def get_soil_carbon(aoi: ee.Geometry | None = None) -> ee.Image:
    """Load mean total soil carbon for iSDA Africa topsoil (0–20 cm).

    Args:
        aoi: Boundary to clip to, or None for the full African extent.

    Returns:
        A static 'soil_carbon' band at 30 m nominal resolution.
    """
    carbon = ee.Image(ISDA_CARBON_COLLECTION).select(
        [ISDA_CARBON_TOPSOIL_BAND], ["soil_carbon"]
    )
    if aoi is not None:
        carbon = carbon.clip(aoi)
    return carbon
