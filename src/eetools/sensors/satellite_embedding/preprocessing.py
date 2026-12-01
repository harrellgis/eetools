from typing import cast

import ee

from eetools.constants import SATELLITE_EMBEDDING_COLLECTION
from eetools.utils import validate_collection_year_range


def validate_satellite_embedding_date_range(
    aoi: ee.Geometry, start_date: ee.Date, end_date: ee.Date
) -> None:
    """Validate the calendar years covered by a Satellite Embedding date window.

    Args:
        aoi: Area over which to check imagery availability.
        start_date: Inclusive start of the date window.
        end_date: Exclusive end, so January 1 of the next year is valid for the latest year.

    Raises:
        ValueError: If start_date is not before end_date, or the years fall outside the record.
    """
    # The year of the last included instant: an end of 1 January excludes that year.
    last_included = end_date.advance(-1, "millisecond")
    start_ms, end_ms, start_year, end_year = cast(
        list[int],
        ee.List(
            [
                start_date.millis(),
                end_date.millis(),
                start_date.get("year"),
                last_included.get("year"),
            ]
        ).getInfo(),
    )
    if start_ms >= end_ms:
        raise ValueError("Invalid date range: start_date must be earlier than end_date.")
    validate_collection_year_range(
        SATELLITE_EMBEDDING_COLLECTION,
        aoi,
        start_year,
        end_year,
        "Satellite Embedding imagery",
    )


def get_satellite_embedding_collection(
    aoi: ee.Geometry,
    start_date: str | ee.Date,
    end_date: str | ee.Date,
    *,
    validate: bool = True,
) -> ee.ImageCollection:
    """Build a Google Satellite Embedding V1 collection over the AOI and date range.

    Images are annual, stamped 1 January, so use whole-year windows. An AOI spanning
    several UTM zones gets one image per tile: reproject to a common CRS before stacking.
    The 64 bands form one vector: use the whole stack (subsets only for RGB display).

    Args:
        aoi: Area used to filter the collection by bounds.
        start_date: Inclusive start. Use January 1 to include that year's images.
        end_date: Exclusive end. Use January 1 of the following year for a whole-year window.
        validate: Check calendar years against the available imagery before building the collection.

    Returns:
        Annual 64-band (``A00``–``A63``) embedding images filtered to the AOI and date range.

    Raises:
        ValueError: If validation is enabled and the requested years are invalid for the AOI.
    """
    start = ee.Date(start_date)
    end = ee.Date(end_date)

    if validate:
        validate_satellite_embedding_date_range(aoi, start, end)

    return (
        ee.ImageCollection(SATELLITE_EMBEDDING_COLLECTION)
        .filterBounds(aoi)
        .filterDate(start, end)
    )


def embedding_similarity(image_a: ee.Image, image_b: ee.Image) -> ee.Image:
    """Compute the per-pixel cosine similarity between two embedding images.

    Satellite Embedding vectors are unit-length, so their dot product equals the cosine
    similarity between the two years' 64-D vectors: ``1`` means identical surface
    conditions and lower values mean greater change — the product's built-in
    change-detection measure. Both images must carry the same embedding bands (the full
    ``A00``–``A63`` stack); pass two annual images (e.g. successive years) over the same
    AOI and CRS.

    Args:
        image_a: First embedding ee.Image (e.g. the earlier year).
        image_b: Second embedding ee.Image (e.g. the later year); must share image_a's bands.

    Returns:
        Single-band ee.Image named 'similarity' holding the per-pixel dot product (cosine similarity, in [-1, 1]) of the two embedding vectors.
    """
    dot = ee.Image(image_a).multiply(ee.Image(image_b)).reduce(ee.Reducer.sum())
    return dot.rename("similarity")
