"""Pure tests for utils.validate_season_months."""

import pytest


def test_validate_season_months_returns_int_pair() -> None:
    from eetools.utils import validate_season_months

    start, end = validate_season_months([1, 12])
    assert (start, end) == (1, 12)
    assert type(start) is int
    assert type(end) is int


@pytest.mark.parametrize(
    ("months", "message"),
    [
        ((1,), r"season_months must be \(start_month, end_month\)"),
        ((12, 12.9), "season_months must be whole months"),
        ((0, 6), "season_months must be in 1-12"),
        ((6, 13), "season_months must be in 1-12"),
        (
            (11, 1),
            "season_months .* crosses the year end.*split a cross-year window into two composites",
        ),
    ],
)
def test_validate_season_months_rejects_invalid_pair(
    months: tuple[int, ...], message: str
) -> None:
    from eetools.utils import validate_season_months

    with pytest.raises(ValueError, match=message):
        validate_season_months(months, "season_months")
