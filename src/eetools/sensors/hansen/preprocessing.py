import ee

from eetools.constants import (
    HANSEN_GAIN_BAND,
    HANSEN_GFC_COLLECTION,
    HANSEN_LOSS_BAND,
    HANSEN_LOSSYEAR_BAND,
    HANSEN_LOSSYEAR_EPOCH,
    HANSEN_LOSSYEAR_MAX,
    HANSEN_TREE_COVER_THRESHOLD,
    HANSEN_TREECOVER_BAND,
)


def get_forest_change_image(aoi: ee.Geometry | None = None) -> ee.Image:
    """Load the Hansen Global Forest Change image, optionally clipped to an AOI.

    The Hansen GFC product is a single static multiband ``ee.Image`` (Landsat-derived
    forest extent and change at 30.92 m). This is the base loader the other functions
    build on, so the asset is referenced in exactly one place.

    Args:
        aoi: Optional area of interest as ee.Geometry; if provided, the image is clipped to it.

    Returns:
        ee.Image with all native Hansen GFC bands (treecover2000, loss, gain, lossyear, first_*, last_*, datamask), clipped to aoi when provided.
    """
    gfc = ee.Image(HANSEN_GFC_COLLECTION)
    if aoi is not None:
        gfc = gfc.clip(aoi)
    return gfc


def get_forest_2000(aoi: ee.Geometry | None = None) -> ee.Image:
    """Return tree canopy cover (%) for the year 2000, clipped to the AOI.

    Args:
        aoi: Area of interest as ee.Geometry; the result is clipped to it (None: unclipped).

    Returns:
        ee.Image with a single 'treecover2000' band (canopy closure %, 0-100) clipped to the AOI.
    """
    forest_2000 = get_forest_change_image().select(HANSEN_TREECOVER_BAND)
    return forest_2000 if aoi is None else forest_2000.clip(aoi)


def get_tree_cover_mask(
    aoi: ee.Geometry | None = None,
    threshold: int = HANSEN_TREE_COVER_THRESHOLD,
) -> ee.Image:
    """Return a binary forest mask based on year-2000 canopy cover.

    Args:
        aoi: Area to clip the mask to (None leaves it unclipped).
        threshold: Minimum year-2000 canopy cover % counted as forest (default HANSEN_TREE_COVER_THRESHOLD).

    Returns:
        ee.Image with one binary band (1 where treecover2000 >= threshold, else 0).
    """
    mask = get_forest_change_image().select(HANSEN_TREECOVER_BAND).gte(threshold)
    return mask if aoi is None else mask.clip(aoi)


def get_forest_loss_image(
    aoi: ee.Geometry | None = None,
    tree_cover_threshold: int = HANSEN_TREE_COVER_THRESHOLD,
) -> ee.Image:
    """Return a binary forest-loss image for pixels forested in 2000.

    Args:
        aoi: Area of interest as ee.Geometry; the result is clipped to it (None: unclipped).
        tree_cover_threshold: Minimum year-2000 canopy cover % counted as forest (default HANSEN_TREE_COVER_THRESHOLD).

    Returns:
        ee.Image with a single binary 'forest_loss' band (1 where year-2000 forest was lost during the study period) clipped to the AOI.
    """
    gfc = get_forest_change_image()
    forest2000 = get_tree_cover_mask(threshold=tree_cover_threshold)
    loss = gfc.select(HANSEN_LOSS_BAND)

    forest_loss = forest2000.And(loss).rename("forest_loss")
    return forest_loss if aoi is None else forest_loss.clip(aoi)


def get_forest_loss_year_image(
    aoi: ee.Geometry | None = None,
    tree_cover_threshold: int = HANSEN_TREE_COVER_THRESHOLD,
) -> ee.Image:
    """Return the year-of-loss image masked to year-2000 forest, clipped to the AOI.

    The 'lossyear' band encodes the loss year as 1-25 (2001-2025); add
    ``HANSEN_LOSSYEAR_EPOCH`` to recover the absolute year.

    Args:
        aoi: Area of interest as ee.Geometry; the result is clipped to it (None: unclipped).
        tree_cover_threshold: Minimum year-2000 canopy cover % counted as forest (default HANSEN_TREE_COVER_THRESHOLD).

    Returns:
        ee.Image with a single 'lossyear' band (1-25, masked to year-2000 forest pixels) clipped to the AOI.
    """
    gfc = get_forest_change_image()
    forest2000 = get_tree_cover_mask(threshold=tree_cover_threshold)
    lossyear = (
        gfc.select(HANSEN_LOSSYEAR_BAND).updateMask(forest2000).rename("lossyear")
    )
    return lossyear if aoi is None else lossyear.clip(aoi)


def get_forest_gain_image(aoi: ee.Geometry) -> ee.Image:
    """Return the binary forest-gain band, clipped to the AOI.

    Gain is a non-forest -> forest change detected over 2000-2012 only; per the dataset
    it was not updated in later versions, so it does not cover the full study period.

    Args:
        aoi: Area of interest as ee.Geometry; the result is clipped to it.

    Returns:
        ee.Image with a single 'gain' band (1 where forest gain occurred 2000-2012) clipped to the AOI.
    """
    gain = get_forest_change_image().select(HANSEN_GAIN_BAND)
    return gain.clip(aoi)


def get_forest_loss_in_period(
    aoi: ee.Geometry,
    start_year: int,
    end_year: int,
    tree_cover_threshold: int = HANSEN_TREE_COVER_THRESHOLD,
) -> ee.Image:
    """Return binary forest loss restricted to a year range, masked to year-2000 forest.

    Source 'lossyear' codes 1-25 represent 2001-2025 and are masked where no loss occurred.
    Unmasking to 0 includes no-loss pixels in area means such as loss fraction.

    Args:
        aoi: Area of interest as ee.Geometry; the result is clipped to it.
        start_year: First loss year to include (inclusive); must be >= HANSEN_LOSSYEAR_EPOCH + 1.
        end_year: Last loss year to include (inclusive); must be <= HANSEN_LOSSYEAR_EPOCH + HANSEN_LOSSYEAR_MAX.
        tree_cover_threshold: Minimum year-2000 canopy cover % counted as forest (default HANSEN_TREE_COVER_THRESHOLD).

    Returns:
        ee.Image with one binary 'forest_loss' band clipped to the AOI, with 1 for
        year-2000 forest lost within the inclusive period and 0 elsewhere.

    Raises:
        ValueError: If the year range is invalid or outside the dataset's coverage.
    """
    min_year = HANSEN_LOSSYEAR_EPOCH + 1
    max_year = HANSEN_LOSSYEAR_EPOCH + HANSEN_LOSSYEAR_MAX
    if start_year > end_year:
        raise ValueError(
            f"start_year ({start_year}) must not exceed end_year ({end_year})."
        )
    if start_year < min_year or end_year > max_year:
        raise ValueError(
            f"Year range [{start_year}, {end_year}] is outside the Hansen GFC coverage "
            f"[{min_year}, {max_year}]."
        )

    gfc = get_forest_change_image()
    forest2000 = get_tree_cover_mask(threshold=tree_cover_threshold)
    # lossyear is masked where no loss occurred; without unmask(0) every no-loss pixel
    # would be masked and an area mean would only see loss pixels.
    lossyear = gfc.select(HANSEN_LOSSYEAR_BAND).unmask(0)

    start_code = start_year - HANSEN_LOSSYEAR_EPOCH
    end_code = end_year - HANSEN_LOSSYEAR_EPOCH
    in_period = lossyear.gte(start_code).And(lossyear.lte(end_code))

    forest_loss = forest2000.And(in_period).rename("forest_loss")
    return forest_loss.clip(aoi)
