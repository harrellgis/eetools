from collections.abc import Sequence

import ee

from eetools.constants import (
    CANOPY_HEIGHT_ASSET_DATES_PROPERTY,
    CANOPY_HEIGHT_ASSET_LICENCE_PROPERTY,
    CANOPY_HEIGHT_ASSET_VERSION_PROPERTY,
    CANOPY_HEIGHT_SOURCE_BAND,
    CHM_VALID_FRACTION_BAND,
    ECHOSAT_BAND_TEMPLATE,
    ECHOSAT_COLLECTION,
    ECHOSAT_SCALE_FACTOR,
    ECHOSAT_SOURCE_BANDS,
    ECHOSAT_YEARS,
    ESA_WC_WATER_CLASS,
    ETH_CANOPY_HEIGHT_2020,
    ETH_CANOPY_HEIGHT_NODATA,
    ETH_CANOPY_HEIGHT_SD_2020,
    GLAD_CANOPY_HEIGHT_2019,
    GLAD_CANOPY_HEIGHT_MAX_M,
    GLAD_FOREST_HEIGHT_2000,
    GLAD_FOREST_HEIGHT_2020,
    GLAD_FOREST_HEIGHT_BANDS,
    GLAD_FOREST_HEIGHT_CHANGE_BAND,
    META_CANOPY_HEIGHT_BAND,
    META_CANOPY_HEIGHT_COLLECTION,
    META_CANOPY_HEIGHT_LICENCE,
    META_CANOPY_HEIGHT_VERSION,
    WOODY_FRACTION_BAND_PREFIX,
    WOODY_FRACTION_HEIGHTS_M,
    WOODY_FRACTION_MAX_PIXELS,
    WOODY_FRACTION_SCALE_M,
)
from eetools.sensors.esa.preprocessing import get_land_cover
from eetools.utils import set_year

# --------------------------------------------------------------------------- #
# Private helpers                                                              #
# --------------------------------------------------------------------------- #


def _height_label(height_m: float) -> str:
    value = float(height_m)
    if value.is_integer():
        return str(int(value))
    return repr(value).replace(".", "p")


def woody_fraction_band_names(heights_m: Sequence[float]) -> list[str]:
    """Return the woody-fraction band names for a set of height thresholds.

    Args:
        heights_m: Height thresholds in metres, e.g. ``(2, 2.5, 5)``.

    Returns:
        list[str]. E.g. ``["woody_frac_h2", "woody_frac_h2p5", "woody_frac_h5"]``.
    """
    return [f"{WOODY_FRACTION_BAND_PREFIX}{_height_label(h)}" for h in heights_m]


# --------------------------------------------------------------------------- #
# Canopy height                                                                #
# --------------------------------------------------------------------------- #


def _is_default_chm(asset: str | None) -> bool:
    return asset is None or asset == META_CANOPY_HEIGHT_COLLECTION


def _get_asset_metadata(asset: str) -> dict:
    """``ee.data.getAsset`` with a readable error when the asset cannot be read."""
    try:
        return ee.data.getAsset(asset)
    except Exception as exc:  # noqa: BLE001 - EE raises a generic EEException
        raise ValueError(
            f"Cannot read canopy height asset '{asset}' ({exc}). Check the ID and "
            "that this Earth Engine project can read it."
        ) from exc


def get_canopy_height(
    aoi: ee.Geometry | None = None,
    *,
    pin_projection: bool = False,
    asset: str | None = None,
) -> ee.Image:
    """Load a canopy height baseline in metres.
    Each CHM is a static baseline: never difference it against another epoch or product (ECHOSAT years only against each other).
    Inspecting a custom asset costs one ee.data.getAsset call.

    Args:
        aoi: Boundary to clip to, or None for the full extent.
        pin_projection: Pin mosaics to the native tile projection before reduceResolution.
            Single-image assets always retain their native projection.
        asset: EE asset ID with metres in its first band. Collections are mosaicked.
            None uses the Meta/WRI 1 m v1 mosaic (2009–2020, ~80% from 2018–2020).

    Returns:
        The first source band renamed to 'canopy_height' (metres).

    Raises:
        ValueError: If the asset is unreadable or is neither an image nor an image collection.
    """
    if _is_default_chm(asset):
        collection = ee.ImageCollection(META_CANOPY_HEIGHT_COLLECTION)
        canopy = collection.mosaic().select(
            [META_CANOPY_HEIGHT_BAND], ["canopy_height"]
        )
        if pin_projection:
            native = collection.first().select(META_CANOPY_HEIGHT_BAND).projection()
            canopy = canopy.setDefaultProjection(native)
    else:
        asset_id = str(asset)
        kind = _get_asset_metadata(asset_id).get("type")
        if kind == "IMAGE":
            canopy = ee.Image(asset_id).select([0], ["canopy_height"])
        elif kind == "IMAGE_COLLECTION":
            collection = ee.ImageCollection(asset_id)
            canopy = collection.mosaic().select([0], ["canopy_height"])
            if pin_projection:
                native = ee.Image(collection.first()).select(0).projection()
                canopy = canopy.setDefaultProjection(native)
        else:
            raise ValueError(
                f"Canopy height asset '{asset_id}' is a {kind}; expected an IMAGE "
                "or IMAGE_COLLECTION."
            )
    if aoi is not None:
        canopy = canopy.clip(aoi)
    return canopy


def canopy_height_asset_info(asset: str | None = None) -> dict[str, str]:
    """Report data-register fields for the canopy height source.
    Custom asset metadata comes from 'version', 'acq_dates' and 'license'.
    Missing properties are reported explicitly, and licence reflects the uploader's record.

    Args:
        asset: EE ID passed to get_canopy_height(), or None for Meta v1 (no EE request).

    Returns:
        'dataset_id', 'version' (e.g. 'v2 (acquired 2017-02-12..2020-02-20)') and 'licence'.

    Raises:
        ValueError: If the asset cannot be read.
    """
    if _is_default_chm(asset):
        return {
            "dataset_id": META_CANOPY_HEIGHT_COLLECTION,
            "version": META_CANOPY_HEIGHT_VERSION,
            "licence": META_CANOPY_HEIGHT_LICENCE,
        }
    asset_id = str(asset)
    props = _get_asset_metadata(asset_id).get("properties", {}) or {}
    version = str(props.get(CANOPY_HEIGHT_ASSET_VERSION_PROPERTY) or "unrecorded")
    dates = props.get(CANOPY_HEIGHT_ASSET_DATES_PROPERTY)
    if dates:
        version = f"{version} (acquired {dates})"
    licence = props.get(CANOPY_HEIGHT_ASSET_LICENCE_PROPERTY)
    return {
        "dataset_id": asset_id,
        "version": version,
        "licence": (
            f"{licence} (from asset property)" if licence else "unrecorded on asset"
        ),
    }


def get_eth_canopy_height_2020(aoi: ee.Geometry | None = None) -> ee.Image:
    """Load the ETH Global Canopy Height 2020 baseline and its uncertainty.
    Built-up areas, snow/ice and permanent water are masked (source code 255).

    Args:
        aoi: Boundary to clip to, or None for the full extent.

    Returns:
        'canopy_height' and 'canopy_height_sd' in metres at the native 10 m projection (CC BY 4.0).
    """
    bands = []
    for asset, name in (
        (ETH_CANOPY_HEIGHT_2020, "canopy_height"),
        (ETH_CANOPY_HEIGHT_SD_2020, "canopy_height_sd"),
    ):
        band = ee.Image(asset).select([CANOPY_HEIGHT_SOURCE_BAND], [name])
        bands.append(band.updateMask(band.neq(ETH_CANOPY_HEIGHT_NODATA)))
    image = ee.Image.cat(bands)
    return image.clip(aoi) if aoi is not None else image


def get_glad_canopy_height_2019(
    aoi: ee.Geometry | None = None, *, pin_projection: bool = False
) -> ee.Image:
    """Load the mosaicked GLAD Global Forest Canopy Height 2019 baseline.
    Codes 101 (water), 102 (snow/ice) and 103 (no data) are masked. The model saturates above ~30 m.
    Code 0 is retained as non-forest, though the GLAD catalog also lists it as no data for the EE copy.

    Args:
        aoi: Boundary to clip to, or None for the full extent.
        pin_projection: Pin the mosaic to the native 30 m tile projection before reduceResolution.

    Returns:
        A single 'canopy_height' band with values of 0–60 metres.
    """
    collection = ee.ImageCollection(GLAD_CANOPY_HEIGHT_2019)
    height = collection.mosaic().select([CANOPY_HEIGHT_SOURCE_BAND], ["canopy_height"])
    height = height.updateMask(height.lte(GLAD_CANOPY_HEIGHT_MAX_M))
    if pin_projection:
        native = collection.first().select(CANOPY_HEIGHT_SOURCE_BAND).projection()
        height = height.setDefaultProjection(native)
    return height.clip(aoi) if aoi is not None else height


def get_glad_forest_height(aoi: ee.Geometry | None = None) -> ee.Image:
    """Load GLAD GLCLU2020 forest height for 2000 and 2020 and their difference.
    Zero is retained for below 3 m, non-forest or water. A change to or from zero crosses the 3 m floor.

    Args:
        aoi: Boundary to clip to, or None for the full extent.

    Returns:
        Two uint8 height bands and a signed int16 change band (2020 minus 2000), all in metres.
    """
    bands = []
    for asset, name in zip(
        (GLAD_FOREST_HEIGHT_2000, GLAD_FOREST_HEIGHT_2020),
        GLAD_FOREST_HEIGHT_BANDS,
        strict=True,
    ):
        bands.append(ee.Image(asset).select([CANOPY_HEIGHT_SOURCE_BAND], [name]))
    height_2000, height_2020 = bands
    change = height_2020.toInt16().subtract(height_2000).toInt16()
    image = ee.Image.cat([*bands, change.rename(GLAD_FOREST_HEIGHT_CHANGE_BAND)])
    return image.clip(aoi) if aoi is not None else image


def _check_echosat_years(years: Sequence[int] | None) -> list[int]:
    if years is None:
        return list(ECHOSAT_YEARS)
    out = [int(y) for y in years]
    if not out:
        raise ValueError("years must name at least one year.")
    missing = sorted(set(out) - set(ECHOSAT_YEARS))
    if missing:
        raise ValueError(
            f"ECHOSAT has no maps for {missing}; available years are "
            f"{list(ECHOSAT_YEARS)}."
        )
    if len(set(out)) != len(out):
        raise ValueError(f"Duplicate years in {out}.")
    return out


def echosat_band_names(years: Sequence[int] | None = None) -> list[str]:
    """Output band names of ``get_echosat``, e.g. ``['canopy_height_2018', ...]``.

    Args:
        years: ECHOSAT years (default every year, 2018-2024).

    Returns:
        list[str], one ``canopy_height_<year>`` per year, in the order given.

    Raises:
        ValueError: If a year is outside 2018-2024, repeated, or ``years`` is empty.
    """
    return [ECHOSAT_BAND_TEMPLATE.format(year=y) for y in _check_echosat_years(years)]


def get_echosat(
    aoi: ee.Geometry | None = None,
    years: Sequence[int] | None = None,
    *,
    mask_water: bool = True,
    pin_projection: bool = False,
) -> ee.Image:
    """Load the mosaicked 10 m ECHOSAT annual canopy heights for 2018–2024.
    Source bands b1–b7 hold int16 centimetres in year order.
    Compare years within ECHOSAT only, and treat changes of a metre or two as noise.

    Args:
        aoi: Boundary used to filter MGRS tiles and clip the mosaic, or None for all tiles.
        years: Years in the desired band order, or None for all years (2018–2024).
        mask_water: Mask ESA WorldCover v200 permanent water (class 80) by default.
            With False, ECHOSAT has no water mask and open water can read ~2.5–5.8 m.
        pin_projection: Pin the mosaic to the first tile's native 10 m UTM projection before reduceResolution.

    Returns:
        One float 'canopy_height_<year>' band in metres per requested year.

    Raises:
        ValueError: If years is empty, contains a duplicate, or includes a year outside 2018–2024.
    """
    wanted = _check_echosat_years(years)
    sources = [ECHOSAT_SOURCE_BANDS[ECHOSAT_YEARS.index(y)] for y in wanted]
    names = echosat_band_names(wanted)
    collection = ee.ImageCollection(ECHOSAT_COLLECTION)
    if aoi is not None:
        collection = collection.filterBounds(aoi)
    height = (
        collection.mosaic()
        .select(sources, names)
        .toFloat()
        .multiply(ECHOSAT_SCALE_FACTOR)
    )
    if mask_water:
        height = height.updateMask(get_land_cover().neq(ESA_WC_WATER_CLASS))
    if pin_projection:
        native = ee.Image(collection.first()).select(sources[0]).projection()
        height = height.setDefaultProjection(native)
    return height.clip(aoi) if aoi is not None else height


def get_echosat_collection(
    aoi: ee.Geometry | None = None,
    years: Sequence[int] | None = None,
    *,
    mask_water: bool = True,
    pin_projection: bool = False,
) -> ee.ImageCollection:
    """ECHOSAT as a time series: one ``canopy_height`` image per year.

    The same data as ``get_echosat``, laid out for the time-series tools
    (``run_site_timeseries``, ``image_collection_to_region_stats_fc``).

    Args:
        aoi: Optional area of interest (see ``get_echosat``).
        years: Years to return (default 2018-2024).
        mask_water: Mask ESA WorldCover permanent water (default True).
        pin_projection: Pin each image to the first tile's native projection (see ``get_echosat``).

    Returns:
        ee.ImageCollection of float ``canopy_height`` images (metres), each with ``year`` and ``system:time_start`` (1 January).

    Raises:
        ValueError: If a year is outside 2018-2024, repeated, or ``years`` is empty.
    """
    wanted = _check_echosat_years(years)
    stack = get_echosat(
        aoi, wanted, mask_water=mask_water, pin_projection=pin_projection
    )
    images = [
        set_year(stack.select([name], ["canopy_height"]), year)
        for year, name in zip(wanted, echosat_band_names(wanted))
    ]
    return ee.ImageCollection(images)


def woody_fraction_from_chm(
    chm: ee.Image | None = None,
    *,
    heights_m: Sequence[float] = WOODY_FRACTION_HEIGHTS_M,
    crs: str,
    crs_transform: list[float] | None = None,
    scale: float = WOODY_FRACTION_SCALE_M,
    max_pixels: int = WOODY_FRACTION_MAX_PIXELS,
) -> ee.Image:
    """Calculate the area-weighted fraction of valid canopy at or above each height threshold.
    Reproject at the end of the pipeline and export with the same crs_transform.
    A static baseline: never difference against another epoch or product. Screen sparse coverage with chm_valid_frac.

    Args:
        chm: Fine single-band height in metres with a fixed projection (pin mosaics with
            get_canopy_height(asset=..., pin_projection=True)). None uses the pinned Meta/WRI 1 m v1 baseline.
        heights_m: Positive thresholds in metres (default 2, 3, 5).
        crs: Output CRS, such as the project UTM zone.
        crs_transform: Preferred output affine [xScale, 0, x0, 0, -yScale, y0], e.g. from
            io.snapped_transform. Overrides scale when supplied.
        scale: Output pixel size in CRS units when crs_transform is None (default 10).
        max_pixels: Input pixels allowed per output pixel (default 256). Increase for coarser grids
            if EE reports "Too many input pixels per output pixel" (1 m to 10 m needs 100).

    Returns:
        Float32 0–1 bands 'woody_frac_h<label>' (e.g. h2p5; share of the *valid* CHM area at or above the height) then 'chm_valid_frac' (valid share of the whole pixel).

    Raises:
        ValueError: If heights_m is empty or has non-positive or duplicate heights, crs_transform
            is not six numbers, or scale or max_pixels is non-positive.
    """
    heights = [float(h) for h in heights_m]
    if not heights:
        raise ValueError("heights_m must contain at least one height.")
    if any(h <= 0 for h in heights):
        raise ValueError(f"heights_m must all be > 0, got {list(heights_m)}.")
    names = woody_fraction_band_names(heights)
    if len(set(names)) != len(names):
        raise ValueError(f"heights_m has duplicates: {list(heights_m)}.")
    if crs_transform is not None and len(crs_transform) != 6:
        raise ValueError(
            f"crs_transform must have 6 elements, got {len(crs_transform)}."
        )
    if scale <= 0 or max_pixels <= 0:
        raise ValueError("scale and max_pixels must be > 0.")

    if chm is None:
        # mosaic() has no usable default projection, which reduceResolution
        # rejects; pin the mosaic to the native (~1 m) projection of its tiles.
        chm = get_canopy_height(pin_projection=True)
    height = ee.Image(chm).select(0)

    def _to_grid(image: ee.Image) -> ee.Image:
        reduced = image.reduceResolution(
            reducer=ee.Reducer.mean(), maxPixels=max_pixels
        )
        if crs_transform is not None:
            return reduced.reproject(
                crs=crs, crsTransform=[float(v) for v in crs_transform]
            )
        return reduced.reproject(crs=crs, scale=scale)

    # gte keeps the CHM mask, so each fraction is over valid CHM pixels only. The
    # mask image is itself unmasked (0 where invalid), so its mean is the valid share.
    bands = [
        _to_grid(height.gte(h).toFloat()).rename(n) for h, n in zip(heights, names)
    ]
    valid = _to_grid(height.mask().gt(0).toFloat()).rename(CHM_VALID_FRACTION_BAND)
    return ee.Image.cat([*bands, valid]).toFloat()
