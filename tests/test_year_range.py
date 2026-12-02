"""Pure tests for utils.validate_collection_year_range (EE lookups mocked)."""

from datetime import UTC, datetime
from unittest.mock import patch

import pytest

from eetools import utils


def _extent(first_year, last_year):
    def ms(year):
        return int(datetime(year, 6, 1, tzinfo=UTC).timestamp() * 1000)

    return {"n": 1, "min": ms(first_year), "max": ms(last_year)}


@pytest.mark.parametrize("years", [(2001, 2024), (2001, 2001), (2024, 2024)])
def test_year_range_inside_record_passes(years):
    with patch.object(utils, "_collection_extent", return_value=_extent(2001, 2024)):
        utils.validate_collection_year_range("C", "AOI", *years, "X")


@pytest.mark.parametrize("years", [(2000, 2010), (2010, 2025)])
def test_year_range_outside_record_raises(years):
    with (
        patch.object(utils, "_collection_extent", return_value=_extent(2001, 2024)),
        pytest.raises(ValueError, match="outside the X record.*2001-2024"),
    ):
        utils.validate_collection_year_range("C", "AOI", *years, "X")


def test_year_range_reversed_raises_before_lookup():
    with (
        patch.object(utils, "_collection_extent") as window,
        pytest.raises(ValueError, match="end_year"),
    ):
        utils.validate_collection_year_range("C", "AOI", 2021, 2020)
    window.assert_not_called()
