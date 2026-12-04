"""Pure tests for season month validation and date windows."""

from unittest.mock import call, patch

import pytest


@pytest.mark.parametrize(
    ("months", "options", "expected"),
    [([1, 12], {}, (1, 12)), ((12, 2), {"allow_cross_year": True}, (12, 2))],
)
def test_validate_season_months_returns_int_pair(
    months: list[int] | tuple[int, int],
    options: dict[str, bool],
    expected: tuple[int, int],
) -> None:
    from eetools.utils import validate_season_months

    start, end = validate_season_months(months, "season_months", **options)
    assert (start, end) == expected
    assert type(start) is int
    assert type(end) is int


@pytest.mark.parametrize(
    ("months", "message", "options"),
    [
        ((1,), r"season_months must be \(start_month, end_month\)", {}),
        ((12, 12.9), "season_months must be whole months", {}),
        ((12, 2.5), "season_months must be whole months", {"allow_cross_year": True}),
        ((0, 6), "season_months must be in 1-12", {}),
        ((6, 13), "season_months must be in 1-12", {}),
        ((12, 0), "season_months must be in 1-12", {"allow_cross_year": True}),
        (
            (11, 1),
            "season_months .* crosses the year end.*split a cross-year window into two composites",
            {},
        ),
    ],
)
def test_validate_season_months_rejects_invalid_pair(
    months: tuple[int | float, ...], message: str, options: dict[str, bool]
) -> None:
    from eetools.utils import validate_season_months

    with pytest.raises(ValueError, match=message):
        validate_season_months(months, "season_months", **options)


@pytest.mark.parametrize(
    ("start_month", "end_month", "start_year"),
    [(12, 2, 2019), (3, 5, 2020)],
)
def test_get_season_window_uses_end_month_year(
    start_month: int, end_month: int, start_year: int
) -> None:
    from eetools.utils import get_season_window

    with patch("eetools.utils.ee.Date") as date:
        get_season_window(2020, start_month, end_month)

    assert date.fromYMD.call_args_list == [
        call(start_year, start_month, 1),
        call(2020, end_month, 1),
    ]
    date.fromYMD.return_value.advance.assert_called_once_with(1, "month")


def test_get_season_window_shifts_server_side_year() -> None:
    from eetools.utils import get_season_window

    with patch("eetools.utils.ee") as ee_mock:
        year = ee_mock.Number.return_value
        get_season_window(year, 12, 2)

    ee_mock.Number.return_value.subtract.assert_called_once_with(1)
    assert ee_mock.Date.fromYMD.call_args_list == [
        call(year.subtract.return_value, 12, 1),
        call(year, 2, 1),
    ]
