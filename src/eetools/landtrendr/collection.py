from datetime import date, timedelta

import ee

from eetools.constants import (
    LANDSAT_C2_ADD_OFFSET,
    LANDSAT_C2_SCALE_FACTOR,
    LANDTRENDR_BAND_MAP,
    LANDTRENDR_COMMON_BANDS,
    LANDTRENDR_DEFAULT_DIST_DIR,
    LANDTRENDR_DIST_DIR,
    LANDTRENDR_DIST_DIR_PROPERTY,
    LANDTRENDR_SEGMENTATION_SELF_BAND,
    LANDTRENDR_SENSORS,
    ROY_OLI_TO_ETM_INTERCEPTS,
    ROY_OLI_TO_ETM_SLOPES,
)
from eetools.sensors.indices import INDEX_REGISTRY, resolve_index_names
from eetools.sensors.landsat.masking import build_cloudfree_landsat_col

# Default loss-positive orientation factor: greenness/moisture indices fall with vegetation
# loss (a NEGATIVE delta), so multiply by -1 so that loss = POSITIVE delta as LandTrendr
# requires. Per-index overrides (e.g. +1 for bare-soil indices) live in LANDTRENDR_DIST_DIR.
# Retained as a module symbol because the output parsers default to it (see outputs.py).
DIST_DIR = LANDTRENDR_DEFAULT_DIST_DIR


def medoid_composite(collection: ee.ImageCollection, bands: list[str]) -> ee.Image:
    """Select the observed pixel nearest the per-band median by summed squared distance.

    Args:
        collection: Source scenes containing all requested bands.
        bands: Band names used for both distance and output.

    Returns:
        Co-registered float32 bands, fully masked with the same band names if the collection is empty.
    """
    collection = ee.ImageCollection(collection)
    has_images = collection.size().gt(0)

    def _real_medoid() -> ee.Image:
        # Cast every scene to a plain float32 first. Multi-sensor scenes carry DIFFERENT
        # bounded float types for the same band — the Roy-harmonized OLI images have a
        # different value range than the TM/ETM+ baseline — which makes median()/
        # qualityMosaic reject the merged collection as non-homogeneous. toFloat() drops the
        # per-sensor bounds so the reductions (and the cross-year LandTrendr collection) see
        # one uniform type.
        cast = collection.select(bands).map(lambda image: image.toFloat())
        median = cast.median()

        def _add_distance(image: ee.Image) -> ee.Image:
            diff = image.select(bands).subtract(median).pow(2).reduce(ee.Reducer.sum())
            # Negate so qualityMosaic (keeps the MAXIMUM) selects the SMALLEST distance.
            return image.addBands(diff.multiply(-1).rename("medoid_distance"))

        return cast.map(_add_distance).qualityMosaic("medoid_distance").select(bands)

    # Both ee.Algorithms.If branches must share one type: float32, matching the cast above.
    empty = ee.Image.constant([0] * len(bands)).rename(bands).toFloat().selfMask()
    return ee.Image(ee.Algorithms.If(has_images, _real_medoid(), empty))


def _harmonize_oli_to_etm(image: ee.Image) -> ee.Image:
    """Transform OLI C2 reflectance to ETM+ as (OLI − intercept) / slope using Roy et al. (2016) coefficients from constants.py."""
    slopes = ee.Image.constant(ROY_OLI_TO_ETM_SLOPES).rename(LANDTRENDR_COMMON_BANDS)
    intercepts = ee.Image.constant(ROY_OLI_TO_ETM_INTERCEPTS).rename(
        LANDTRENDR_COMMON_BANDS
    )
    return image.select(LANDTRENDR_COMMON_BANDS).subtract(intercepts).divide(slopes)


def _prep_scene(image: ee.Image, source_bands: list[str], is_oli: bool) -> ee.Image:
    """Scale cloud-free Landsat C2 L2 bands in BLUE,GREEN,RED,NIR,SWIR1,SWIR2 order, harmonize OLI, and preserve system:time_start."""
    source = image
    scaled = (
        image.select(source_bands)
        .multiply(LANDSAT_C2_SCALE_FACTOR)
        .add(LANDSAT_C2_ADD_OFFSET)
        .rename(LANDTRENDR_COMMON_BANDS)
    )
    if is_oli:
        scaled = _harmonize_oli_to_etm(scaled)
    return ee.Image(scaled.copyProperties(source, ["system:time_start"]))


def _growing_season_range(
    year: int, start_day: str, end_day: str
) -> tuple[ee.Date, ee.Date]:
    """Build the MM-DD season window with an inclusive end, in the next year if end_day precedes start_day."""
    start = date.fromisoformat(f"{year}-{start_day}")
    end = date.fromisoformat(f"{year if start_day <= end_day else year + 1}-{end_day}")
    # filterDate ends are exclusive, so step one day past the inclusive end.
    return ee.Date(start.isoformat()), ee.Date((end + timedelta(days=1)).isoformat())


def _natural_index(composite: ee.Image, index: str) -> ee.Image:
    """Compute the named index in its natural sign via LANDTRENDR_BAND_MAP, raising ValueError for unknown or unsupported indices."""
    # Validate the index is known and computable from the common bands (raises otherwise).
    resolve_index_names(LANDTRENDR_BAND_MAP, indices=[index])
    return INDEX_REGISTRY[index].compute(composite, LANDTRENDR_BAND_MAP)


def _segmentation_band(composite: ee.Image, index: str) -> ee.Image:
    """Orient the named band loss-positive via LANDTRENDR_DIST_DIR (default DIST_DIR), raising ValueError for unknown or unsupported indices."""
    band = _natural_index(composite, index)
    dist_dir = LANDTRENDR_DIST_DIR.get(index, LANDTRENDR_DEFAULT_DIST_DIR)
    # Orient loss-positive so LandTrendr sees vegetation loss / degradation as a rise.
    return band.multiply(dist_dir).rename(index)


def build_annual_composite(
    aoi: ee.Geometry,
    year: int,
    start_day: str = "01-01",
    end_day: str = "12-31",
    sensors: tuple[str, ...] = ("L5", "L7", "L8", "L9"),
) -> ee.Image:
    """Build a cloud-masked Landsat medoid reflectance composite for the growing season.
    Scale scenes to common bands and Roy-harmonize Landsat 8/9 to the Landsat 5/7 baseline.
    Sensors without scenes contribute nothing.

    Args:
        aoi: Area to composite.
        year: Calendar year in which the season starts.
        start_day: Inclusive season start (MM-DD), January 1 by default.
        end_day: Inclusive season end (MM-DD), December 31 by default.
            An end before start_day falls in the following year.
        sensors: LANDTRENDR_SENSORS keys to fuse, defaulting to L5, L7, L8 and L9.

    Returns:
        Float32 LANDTRENDR_COMMON_BANDS, fully masked if no scenes remain, with system:time_start set to August 1 of year.
    """
    start, end = _growing_season_range(year, start_day, end_day)

    prepped = None
    for sensor in sensors:
        collection_id, source_bands, is_oli = LANDTRENDR_SENSORS[sensor]
        scenes = build_cloudfree_landsat_col(aoi, start, end, collection_id).map(
            lambda img, sb=source_bands, oli=is_oli: _prep_scene(img, sb, oli)
        )
        prepped = scenes if prepped is None else prepped.merge(scenes)

    composite = medoid_composite(ee.ImageCollection(prepped), LANDTRENDR_COMMON_BANDS)
    return ee.Image(
        composite.set("system:time_start", ee.Date.fromYMD(year, 8, 1).millis())
    )


def build_landtrendr_collection(
    aoi: ee.Geometry,
    start_year: int,
    end_year: int,
    segmentation_index: str = "NBR",
    ftv_indices: list[str] | None = None,
    start_day: str = "01-01",
    end_day: str = "12-31",
    sensors: tuple[str, ...] = ("L5", "L7", "L8", "L9"),
) -> ee.ImageCollection:
    """Build one harmonized Landsat medoid index image per year for LandTrendr.
    Use get_fitted_stack(index=None) for dense annual fits from the natural-signed duplicate.
    The raw LandTrendr fitted row contains only years with valid observations at each pixel.

    Args:
        aoi: Area to composite.
        start_year: First composite year (inclusive).
        end_year: Last composite year (inclusive).
        segmentation_index: INDEX_REGISTRY name supported by LANDTRENDR_BAND_MAP (default NBR), segmented loss-positive.
        ftv_indices: Additional natural-signed fit-to-vertices indices, excluding segmentation_index (None adds none).
        start_day: Inclusive season start (MM-DD), January 1 by default.
        end_day: Inclusive season end (MM-DD), in the next year if before start_day.
        sensors: Landsat sensors to fuse (default all of L5/L7/L8/L9).

    Returns:
        Time-sorted series with bands [segmentation_index, LANDTRENDR_SEGMENTATION_SELF_BAND (natural sign), *ftv_indices],
        carrying the segmentation index's orientation as the LANDTRENDR_DIST_DIR_PROPERTY property.

    Raises:
        ValueError: If start_year > end_year, an FTV index duplicates the segmentation index,
            or any requested index is unknown or not computable from the Landsat common bands.
    """
    if start_year > end_year:
        raise ValueError(
            f"start_year ({start_year}) must not exceed end_year ({end_year})."
        )
    ftv = list(ftv_indices or [])
    if segmentation_index in ftv:
        raise ValueError(
            f"ftv_indices must not repeat the segmentation index {segmentation_index!r}; "
            "the fitted segmentation index comes from the LandTrendr output directly."
        )

    def _annual_lt_image(year: int) -> ee.Image:
        composite = build_annual_composite(aoi, year, start_day, end_day, sensors)
        seg = _segmentation_band(composite, segmentation_index)
        seg_self = _natural_index(composite, segmentation_index).rename(
            LANDTRENDR_SEGMENTATION_SELF_BAND
        )
        bands = [seg, seg_self] + [_natural_index(composite, idx) for idx in ftv]
        stack = ee.Image.cat(bands)
        return ee.Image(
            stack.set("system:time_start", composite.get("system:time_start"))
        )

    images = [_annual_lt_image(y) for y in range(start_year, end_year + 1)]
    dist_dir = LANDTRENDR_DIST_DIR.get(segmentation_index, LANDTRENDR_DEFAULT_DIST_DIR)
    return ee.ImageCollection(
        ee.ImageCollection(images)
        .sort("system:time_start")
        .set(LANDTRENDR_DIST_DIR_PROPERTY, dist_dir)
    )
