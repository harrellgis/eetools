import ee

from eetools.constants import (
    S1_ANGLE_BAND,
    S1_DEFAULT_INSTRUMENT_MODE,
    S1_DEFAULT_ORBIT_PASS,
    S1_DEFAULT_POLARIZATIONS,
    S1_GRD_COLLECTION,
)
from eetools.sensors.sentinel1.masking import apply_speckle_filter, mask_edges
from eetools.sensors.sentinel1.terrain import normalize_terrain
from eetools.utils import validate_collection_date_range


def validate_s1_grd_date_range(
    aoi: ee.Geometry, start_date: ee.Date, end_date: ee.Date
) -> None:
    """Validate that the requested date window overlaps available Sentinel-1 GRD imagery
    over the AOI.

    Args:
        aoi: Area of interest as ee.Geometry.
        start_date: Requested start date as ee.Date.
        end_date: Requested end date as ee.Date.

    Returns:
        None. Raises ValueError if the date range falls outside the available Sentinel-1 GRD data extent.
    """
    validate_collection_date_range(
        collection_id=S1_GRD_COLLECTION,
        aoi=aoi,
        start_date=start_date,
        end_date=end_date,
        sensor_label="Sentinel-1 GRD imagery",
    )


def get_s1_grd_collection(
    aoi: ee.Geometry,
    start_date: ee.Date,
    end_date: ee.Date,
    polarizations: list[str] | None = None,
    instrument_mode: str = S1_DEFAULT_INSTRUMENT_MODE,
    orbit_pass: str | None = S1_DEFAULT_ORBIT_PASS,
    apply_edge_masking: bool = True,
    apply_speckle_filtering: bool = True,
    apply_terrain_normalization: bool = False,
    terrain_elevation: ee.Image | None = None,
) -> ee.ImageCollection:
    """Build a filtered COPERNICUS/S1_GRD backscatter collection.
    Keep a single orbit pass for consistent look geometry across a time series.
    For averages, convert dB to linear power or use COPERNICUS/S1_GRD_FLOAT.

    Args:
        aoi: Region used to filter scene footprints.
        start_date: Inclusive acquisition start.
        end_date: Exclusive acquisition end.
        polarizations: Bands each scene must carry and that the result retains; default ['VV', 'VH'].
        instrument_mode: Mode to keep, 'IW' (default), 'EW' or 'SM'.
        orbit_pass: 'ASCENDING' or 'DESCENDING' (default); None disables orbit filtering.
        apply_edge_masking: True (default) masks low-backscatter scene edges.
        apply_speckle_filtering: True (default) applies a focal-median filter.
        apply_terrain_normalization: True corrects slope effects and returns gamma0 instead of sigma0 (see
            ``terrain.normalize_terrain`` for its limits); default False.
        terrain_elevation: Elevation in metres for normalization, defaulting to Copernicus GLO-30.

    Returns:
        Requested backscatter bands in dB without spectral indices, with edge masking and speckle filtering per the flags.
    """
    if terrain_elevation is not None and not apply_terrain_normalization:
        raise ValueError("terrain_elevation requires apply_terrain_normalization=True")

    pols = (
        list(polarizations)
        if polarizations is not None
        else list(S1_DEFAULT_POLARIZATIONS)
    )

    validate_s1_grd_date_range(aoi, start_date, end_date)

    col = (
        ee.ImageCollection(S1_GRD_COLLECTION)
        .filterBounds(aoi)
        .filterDate(start_date, end_date)
    )
    for pol in pols:
        col = col.filter(ee.Filter.listContains("transmitterReceiverPolarisation", pol))
    col = col.filter(ee.Filter.eq("instrumentMode", instrument_mode))
    if orbit_pass is not None:
        col = col.filter(ee.Filter.eq("orbitProperties_pass", orbit_pass))

    if apply_terrain_normalization:

        def _filter_and_normalize(image: ee.Image) -> ee.Image:
            source = image.select([*pols, S1_ANGLE_BAND])
            filtered = source.select(pols)
            if apply_edge_masking:
                filtered = mask_edges(filtered)
            if apply_speckle_filtering:
                filtered = apply_speckle_filter(filtered)
            # Back onto the source: the speckle filter drops the properties, platformHeading too.
            return normalize_terrain(
                source.addBands(filtered, None, True), elevation=terrain_elevation
            )

        return col.map(_filter_and_normalize)

    col = col.select(pols)

    if apply_edge_masking:
        col = col.map(mask_edges)
    if apply_speckle_filtering:
        col = col.map(apply_speckle_filter)

    return col
