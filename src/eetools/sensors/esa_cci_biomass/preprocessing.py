"""ESA CCI Biomass v6 above-ground biomass (100 m) and its published change pairs."""

from collections.abc import Sequence

import ee

from eetools.constants import (
    ESA_CCI_AGB_BANDS,
    ESA_CCI_AGB_CHANGE_BANDS,
    ESA_CCI_AGB_COLLECTION,
    ESA_CCI_AGB_DIFF_COLLECTION,
    ESA_CCI_AGB_DIFF_NAME,
    ESA_CCI_AGB_DIFF_PAIRS,
    ESA_CCI_AGB_YEARS,
)
from eetools.utils import set_year


def _check_years(years: Sequence[int]) -> list[int]:
    years = list(years)
    if not years:
        raise ValueError("years must name at least one year.")
    missing = sorted(set(years) - set(ESA_CCI_AGB_YEARS))
    if missing:
        raise ValueError(
            f"ESA CCI AGB v6 has no maps for {missing}; available years are "
            f"{list(ESA_CCI_AGB_YEARS)}."
        )
    return years


def _agb_year(aoi: ee.Geometry, year: int) -> ee.Image:
    """Build the float biomass bands for one year."""
    image = ee.Image(
        ee.ImageCollection(ESA_CCI_AGB_COLLECTION)
        .filterDate(f"{year}-01-01", f"{year + 1}-01-01")
        .filterBounds(aoi)
        .first()
    )
    return set_year(image.select(ESA_CCI_AGB_BANDS).toFloat(), year)


def get_esa_cci_agb(
    aoi: ee.Geometry, years: Sequence[int] | None = None
) -> ee.ImageCollection:
    """Load ESA CCI Biomass v6 living-tree above-ground woody biomass and uncertainty.
    Each map has 100 m pixels. Zero-valued no-data pixels are masked.

    Args:
        aoi: Area used to filter the collection.
        years: Map years (default all: 2007, 2010 and 2015–2022 in ESA_CCI_AGB_YEARS), validated locally.

    Returns:
        Float 'AGB' (oven-dry Mg/ha) and 'SD' (per-pixel Mg/ha), with integer 'year' and 'system:time_start' (1 January).

    Raises:
        ValueError: If years is empty or includes a year without a map.
    """
    year_list = _check_years(ESA_CCI_AGB_YEARS if years is None else years)
    return ee.ImageCollection([_agb_year(aoi, year) for year in year_list])


def get_esa_cci_agb_change(
    aoi: ee.Geometry, start_year: int, end_year: int
) -> ee.Image:
    """Calculate above-ground biomass change and attach the published uncertainty.
    Use only ESA_CCI_AGB_DIFF_PAIRS: consecutive years in 2015–2022, 2007–2010 and 2010–2020.
    'agb_change' is later minus earlier main AGB map; its SD and QF come from ESA_CCI_AGB_DIFF (other pairs lack them).

    Args:
        aoi: Area used to filter both collections.
        start_year: Earlier map year to subtract from the later map.
        end_year: Later map year.

    Returns:
        Float 'agb_change' and 'agb_change_sd' (Mg/ha), int 'agb_change_qf' (codes in product guide), and 'start_year'/'end_year' properties.

    Raises:
        ValueError: If (start_year, end_year) is not a published change pair.
    """
    if (start_year, end_year) not in ESA_CCI_AGB_DIFF_PAIRS:
        raise ValueError(
            f"No published ESA CCI AGB change for {start_year}-{end_year}; pairs are "
            f"{list(ESA_CCI_AGB_DIFF_PAIRS)}."
        )
    change = (
        _agb_year(aoi, end_year)
        .select("AGB")
        .subtract(_agb_year(aoi, start_year).select("AGB"))
    )
    diff = ee.Image(
        ee.ImageCollection(ESA_CCI_AGB_DIFF_COLLECTION)
        .filter(
            ee.Filter.eq(
                "system:index",
                ESA_CCI_AGB_DIFF_NAME.format(start=start_year, end=end_year),
            )
        )
        .first()
    )
    return (
        ee.Image.cat(
            [
                change,
                diff.select("AGB_DIFF_SD").toFloat(),
                diff.select("AGB_DIFF_QF"),
            ]
        )
        .rename(ESA_CCI_AGB_CHANGE_BANDS)
        .set({"start_year": start_year, "end_year": end_year})
    )
