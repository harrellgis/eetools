"""Exercise date and year validation without an Earth Engine session."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from eetools import utils

DAY_MS = 86_400_000


@pytest.mark.parametrize("start_day", [10, 9])
def test_validate_collection_date_range_start_on_first_image_day(
    start_day: int,
) -> None:
    extent = {
        "n": 2,
        "min": 10 * DAY_MS + 8 * 3_600_000,  # 08:00 UTC
        "max": 40 * DAY_MS,
        "start": start_day * DAY_MS,
        "end": 20 * DAY_MS,
    }
    start = SimpleNamespace(millis=lambda: extent["start"])
    end = SimpleNamespace(millis=lambda: extent["end"])
    with patch.object(utils, "_collection_extent", return_value=extent):
        if start_day == 10:
            utils.validate_collection_date_range("C", "AOI", start, end)
        else:
            with pytest.raises(ValueError, match="earlier than the first"):
                utils.validate_collection_date_range("C", "AOI", start, end)


@pytest.mark.parametrize("first_day", [10, 40], ids=["last-image", "single-image"])
@pytest.mark.parametrize("start_offset_ms", [0, 1])
def test_validate_collection_date_range_start_on_newest_image(
    first_day: int, start_offset_ms: int
) -> None:
    extent = {
        "n": 1 if first_day == 40 else 2,
        "min": first_day * DAY_MS,
        "max": 40 * DAY_MS,
        "start": 40 * DAY_MS + start_offset_ms,
        "end": 41 * DAY_MS,
    }
    start = SimpleNamespace(millis=lambda: extent["start"])
    end = SimpleNamespace(millis=lambda: extent["end"])
    with patch.object(utils, "_collection_extent", return_value=extent):
        if start_offset_ms == 0:
            utils.validate_collection_date_range("C", "AOI", start, end)
        else:
            with pytest.raises(ValueError, match="is after the most recent"):
                utils.validate_collection_date_range("C", "AOI", start, end)


@pytest.mark.parametrize("end_day", [41, 42])
def test_validate_collection_date_range_end_is_exclusive(end_day: int) -> None:
    extent = {
        "n": 2,
        "min": 10 * DAY_MS,
        "max": 40 * DAY_MS,
        "start": 20 * DAY_MS,
        "end": end_day * DAY_MS,
    }
    start = SimpleNamespace(millis=lambda: extent["start"])
    end = SimpleNamespace(millis=lambda: extent["end"])
    with patch.object(utils, "_collection_extent", return_value=extent):
        if end_day == 41:
            utils.validate_collection_date_range("C", "AOI", start, end)
        else:
            with pytest.raises(
                ValueError, match="later than the end of the most recent"
            ):
                utils.validate_collection_date_range("C", "AOI", start, end)


@pytest.mark.parametrize(
    ("max_end", "last_end_day"),
    [(71 * DAY_MS, 71), (41 * DAY_MS, 41), (41 * DAY_MS - 1000, 41), (None, 41)],
    ids=["monthly", "daily-midnight", "daily-within-day", "missing-time-end"],
)
def test_validate_collection_date_range_end_of_image_period(
    max_end: int | None, last_end_day: int
) -> None:
    extent = {"n": 2, "min": 10 * DAY_MS, "max": 40 * DAY_MS, "max_end": max_end}
    start = SimpleNamespace(millis=lambda: 20 * DAY_MS)
    with patch.object(utils, "_collection_extent", return_value=extent):
        for end_day in (last_end_day, last_end_day + 1):
            extent |= {"start": 20 * DAY_MS, "end": end_day * DAY_MS}
            end = SimpleNamespace(millis=lambda e=end_day * DAY_MS: e)
            if end_day == last_end_day:
                utils.validate_collection_date_range("C", "AOI", start, end)
            else:
                with pytest.raises(ValueError, match="later than the end of the most"):
                    utils.validate_collection_date_range("C", "AOI", start, end)


def test_get_available_window_rejects_empty_collection() -> None:
    with (
        patch.object(utils.ee, "ImageCollection"),
        patch.object(utils.ee, "Dictionary") as dictionary,
    ):
        dictionary.return_value.getInfo.return_value = {"n": 0}
        with pytest.raises(ValueError, match=r"^No GEDI found for the provided AOI\.$"):
            utils.get_available_window("C", "AOI", "GEDI")
        dictionary.return_value.getInfo.assert_called_once_with()


def test_validate_collection_date_range_makes_one_getinfo() -> None:
    from unittest.mock import MagicMock, patch

    from eetools import utils

    day = 86_400_000
    info = {
        "n": 3,
        "min": 10 * day,
        "max": 40 * day,
        "start": 20 * day,
        "end": 30 * day,
    }
    with patch.object(utils, "ee") as ee:
        ee.Dictionary.return_value.getInfo.return_value = info
        start, end = MagicMock(), MagicMock()
        utils.validate_collection_date_range("C", "AOI", start, end)
    ee.Dictionary.return_value.getInfo.assert_called_once_with()
    start.millis.return_value.getInfo.assert_not_called()
