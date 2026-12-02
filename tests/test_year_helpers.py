import pytest

from eetools.utils import validate_year_order


@pytest.mark.parametrize("end_year", [2020, 2021])
def test_validate_year_order_accepts_equal_and_increasing_years(end_year: int) -> None:
    assert validate_year_order(2020, end_year) is None


def test_validate_year_order_rejects_decreasing_years() -> None:
    with pytest.raises(ValueError) as error:
        validate_year_order(2020, 2019)
    assert str(error.value) == "end_year (2019) must be >= start_year (2020)."
