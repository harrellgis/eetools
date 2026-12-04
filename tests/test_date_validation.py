"""Exercise date and year validation without an Earth Engine session."""

from datetime import datetime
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
    ("max_end", "last_end"),
    [
        ("2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"),
        ("2025-12-02T00:00:00+00:00", "2025-12-02T00:00:00+00:00"),
        ("2025-12-01T23:59:59+00:00", "2025-12-02T00:00:00+00:00"),
        (None, "2025-12-02T00:00:00+00:00"),
    ],
    ids=["monthly", "daily-midnight", "daily-within-day", "missing-time-end"],
)
def test_validate_collection_date_range_end_of_image_period(
    max_end: str | None, last_end: str
) -> None:
    first_ms = int(
        datetime.fromisoformat("2025-11-01T00:00:00+00:00").timestamp() * 1000
    )
    newest_ms = int(
        datetime.fromisoformat("2025-12-01T00:00:00+00:00").timestamp() * 1000
    )
    end_ms = int(datetime.fromisoformat(last_end).timestamp() * 1000)
    extent = {
        "n": 2,
        "min": first_ms,
        "max": newest_ms,
        "max_end": (
            int(datetime.fromisoformat(max_end).timestamp() * 1000) if max_end else None
        ),
        "start": first_ms,
        "end": end_ms,
    }
    start = SimpleNamespace(millis=lambda: extent["start"])
    end = SimpleNamespace(millis=lambda: extent["end"])
    with patch.object(utils, "_collection_extent", return_value=extent):
        utils.validate_collection_date_range("C", "AOI", start, end)
        extent["end"] = end_ms + DAY_MS
        with pytest.raises(ValueError, match="later than the end of the most recent"):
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
