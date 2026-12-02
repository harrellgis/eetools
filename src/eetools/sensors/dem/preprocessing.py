import ee

from eetools.constants import (
    COPERNICUS_DEM_BAND,
    COPERNICUS_DEM_COLLECTION,
    ELEVATION_BAND,
)


def get_copernicus_dem(aoi: ee.Geometry | None = None) -> ee.Image:
    """Load and mosaic the Copernicus DEM GLO-30 at its native projection.

    Args:
        aoi: Boundary to clip to, or None for the full extent.

    Returns:
        'elevation' (metres above the EGM2008 geoid), pinned to the native 30 m projection so slope and aspect run at 30 m.
    """
    collection = ee.ImageCollection(COPERNICUS_DEM_COLLECTION)
    native_projection = collection.first().projection()
    dem = (
        collection.mosaic()
        .setDefaultProjection(native_projection)
        .select([COPERNICUS_DEM_BAND], [ELEVATION_BAND])
    )
    if aoi is not None:
        dem = dem.clip(aoi)
    return dem


def get_terrain(
    aoi: ee.Geometry | None = None,
    elevation: ee.Image | None = None,
    add_elevation: bool = True,
) -> ee.Image:
    """Derive slope, aspect and hillshade with ee.Terrain.products.

    Args:
        aoi: Boundary to clip to, or None for the full extent of the DEM.
        elevation: Elevation in metres with one band or a band named 'elevation'.
            None loads the Copernicus DEM GLO-30 via get_copernicus_dem().
        add_elevation: Include the 'elevation' band by default. False returns only the terrain products.

    Returns:
        'slope' and 'aspect' (degrees), 'hillshade' (unsigned byte) and optional 'elevation' in the DEM projection.
    """
    if elevation is None:
        elevation = get_copernicus_dem(aoi=aoi)
    elif aoi is not None:
        elevation = ee.Image(elevation).clip(aoi)

    terrain = ee.Terrain.products(elevation)

    if not add_elevation:
        terrain = terrain.select(["slope", "aspect", "hillshade"])

    return terrain


def get_tpi(
    elevation: ee.Image | None = None,
    radius_m: float = 500,
) -> ee.Image:
    """Topographic position index: elevation minus its circular-neighbourhood mean.

    Positive values are ridges and upper slopes, negative values valleys.

    Args:
        elevation: Optional single-band elevation ee.Image (metres); defaults to the
            Copernicus DEM GLO-30.
        radius_m: Neighbourhood radius in metres (default 500).

    Returns:
        ee.Image with a single 'tpi' band (metres), in the elevation image's projection.
    """
    if elevation is None:
        elevation = get_copernicus_dem()
    elevation = ee.Image(elevation)
    mean = elevation.focalMean(radius=radius_m, kernelType="circle", units="meters")
    return elevation.subtract(mean).rename("tpi")
