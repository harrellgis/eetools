"""Tests for the FIRMS active-fire builder and per-region annual counts."""

from collections.abc import Callable
from types import ModuleType
from unittest.mock import call, patch

import pytest

from eetools import constants
from eetools.sensors.firms import preprocessing as firms


def test_firms_constants():
    assert constants.FIRMS_COLLECTION == "FIRMS"
    assert constants.FIRMS_BANDS == ["T21", "confidence"]
    assert constants.FIRMS_DEFAULT_MIN_CONFIDENCE == 30
    assert constants.FIRMS_NATIVE_SCALE_M == 1000


@pytest.mark.parametrize("bad", [-1, 101])
def test_get_firms_rejects_bad_confidence(bad):
    with pytest.raises(ValueError, match="min_confidence"):
        firms.get_firms("AOI", "2020-01-01", "2021-01-01", min_confidence=bad)


def test_get_firms_builds_filtered_collection():
    with (
        patch.object(firms, "ee") as mock_ee,
        patch.object(firms, "validate_collection_date_range") as validate,
    ):
        firms.get_firms("AOI", "2020-01-01", "2021-01-01", min_confidence=80)
    assert validate.call_args.kwargs["collection_id"] == "FIRMS"
    mock_ee.ImageCollection.assert_called_once_with("FIRMS")
    col = mock_ee.ImageCollection.return_value.filterDate.return_value
    col.filterBounds.assert_called_once_with("AOI")
    col.filterBounds.return_value.select.assert_called_once_with(["T21", "confidence"])


def test_get_firms_noaa20_collection() -> None:
    with (
        patch.object(firms, "ee") as mock_ee,
        patch.object(firms, "validate_collection_date_range") as validate,
        patch.object(firms, "add_fire_band") as add_fire_band,
    ):
        firms.get_firms("AOI", "2024-01-01", "2025-01-01", source="noaa20")
        collection_id = "NASA/LANCE/NOAA20_VIIRS/C2"
        assert validate.call_args.kwargs["collection_id"] == collection_id
        mock_ee.ImageCollection.assert_called_once_with(collection_id)
        collection = mock_ee.ImageCollection.return_value.filterDate.return_value
        select = collection.filterBounds.return_value.select
        select.assert_called_once_with(["Bright_ti4", "confidence"])
        select.return_value.map.call_args.args[0]("IMAGE")
        add_fire_band.assert_called_once_with("IMAGE", 1, mask_band="Bright_ti4")


def test_get_firms_rejects_unknown_source() -> None:
    with pytest.raises(ValueError, match="source"):
        firms.get_firms("AOI", "2024-01-01", "2025-01-01", source="unknown")


def test_get_firms_rejects_bad_noaa20_confidence() -> None:
    with pytest.raises(ValueError, match="min_confidence"):
        firms.get_firms("AOI", "2024-01-01", "2025-01-01", 3, source="noaa20")


def test_firms_counts_forwards_noaa20_source() -> None:
    with (
        patch.object(firms, "ee"),
        patch.object(firms, "get_firms") as get_firms,
        patch.object(firms, "annual_region_table") as annual_region_table,
    ):
        firms.firms_counts(
            "REGIONS", 2024, 2024, scale=375, min_confidence=2, source="noaa20"
        )
    assert get_firms.call_args.args[1:] == ("2024-01-01", "2025-01-01", 2)
    assert get_firms.call_args.kwargs["source"] == "noaa20"
    assert annual_region_table.call_args.kwargs["scale"] == 375


@pytest.mark.parametrize(
    "kwargs, match",
    [
        ({"start_year": 2021, "end_year": 2020, "scale": 1000}, "end_year"),
        ({"start_year": 2020, "end_year": 2021, "scale": 0}, "scale must be positive"),
    ],
)
def test_firms_counts_rejects_bad_args(kwargs, match):
    with patch.object(firms, "get_firms") as get_firms:
        with pytest.raises(ValueError, match=match):
            firms.firms_counts("REGIONS", **kwargs)
    get_firms.assert_not_called()


def test_firms_counts_one_unweighted_sum_per_year() -> None:
    with (
        patch.object(firms, "ee") as mock_ee,
        patch.object(firms, "get_firms") as get_firms,
        patch.object(firms, "annual_region_table") as annual_region_table,
    ):
        result = firms.firms_counts(
            "REGIONS", 2019, 2021, scale=1000, min_confidence=50, id_property="plot_id"
        )
        annual_region_table.assert_called_once()
        image_for_year, regions, start_year, end_year = (
            annual_region_table.call_args.args
        )
        assert (regions, start_year, end_year) == (
            mock_ee.FeatureCollection.return_value,
            2019,
            2021,
        )
        reducer = mock_ee.Reducer.sum.return_value.unweighted.return_value
        assert annual_region_table.call_args.kwargs == {
            "reducer": reducer,
            "scale": 1000,
            "value_name": "fire_count",
            "id_property": "plot_id",
        }
        assert result is annual_region_table.return_value

        images = [image_for_year(year) for year in range(2019, 2022)]

    # A non-zero error margin, so planar (projected-CRS) regions work.
    regions.geometry.assert_called_once_with(constants.REGION_BOUNDS_MAX_ERROR_M)
    regions.geometry.return_value.bounds.assert_called_once_with(
        constants.REGION_BOUNDS_MAX_ERROR_M
    )
    get_firms.assert_called_once_with(
        regions.geometry.return_value.bounds.return_value,
        "2019-01-01",
        "2022-01-01",
        50,
        source="modis",
    )
    fires = get_firms.return_value.select.return_value
    assert [c.args for c in fires.filterDate.call_args_list] == [
        ("2019-01-01", "2020-01-01"),
        ("2020-01-01", "2021-01-01"),
        ("2021-01-01", "2022-01-01"),
    ]
    total = fires.filterDate.return_value.sum.return_value
    assert total.unmask.call_args_list == [call(0, False)] * 3
    rename = total.unmask.return_value.rename
    assert rename.call_args_list == [call(constants.FIRMS_FIRE_BAND)] * 3
    assert images == [rename.return_value] * 3


@pytest.mark.ee
@pytest.mark.parametrize("confidence, expected", [(29, 0), (30, 1), (95, 1)])
def test_add_fire_band_threshold(ee_session, first_value, confidence, expected):
    import ee

    image = ee.Image.constant([330, confidence]).rename(["T21", "confidence"])
    assert first_value(firms.add_fire_band(image), "fire") == expected


@pytest.mark.ee
@pytest.mark.slow
def test_firms_counts_real(ee_session):
    """Real FIRMS over a fire-prone savanna window: integer counts, one row per year."""
    import ee

    region = ee.Geometry.Rectangle([34.5, -1.6, 34.7, -1.4])  # Mara savanna, Kenya
    regions = ee.FeatureCollection([ee.Feature(region, {"site_id": "s1"})])
    rows = firms.firms_counts(regions, 2019, 2020, scale=1000).getInfo()["features"]
    props = sorted((f["properties"] for f in rows), key=lambda p: p["year"])
    assert [p["year"] for p in props] == [2019, 2020]
    assert all(p["region_id"] == "s1" for p in props)
    assert all(
        p["fire_count"] >= 0 and float(p["fire_count"]).is_integer() for p in props
    )
    assert sum(p["fire_count"] for p in props) > 0


@pytest.mark.ee
@pytest.mark.slow
def test_firms_counts_planar_utm_region(ee_session):
    """A planar window in a UTM CRS (as tgbs_rs sends) needs a bounds error margin."""
    import ee

    # 2 km window near the Mara test box, planar in UTM 36S.
    region = ee.Geometry.Rectangle(
        [722000, 9823000, 724000, 9825000], "EPSG:32736", False
    )
    regions = ee.FeatureCollection([ee.Feature(region, {"site_id": "w1"})])
    rows = firms.firms_counts(regions, 2019, 2019, scale=1000).getInfo()["features"]
    assert [f["properties"]["region_id"] for f in rows] == ["w1"]


@pytest.mark.ee
@pytest.mark.parametrize(
    "detected, confidence, expected",
    [(False, 0, 255), (True, 0, 0), (True, 1, 1), (True, 2, 1)],
)
def test_add_fire_band_noaa20(
    ee_session: ModuleType,
    first_value: Callable[[object, str], int],
    detected: bool,
    confidence: int,
    expected: int,
) -> None:
    ee = ee_session

    brightness = (
        ee.Image.constant(330)
        .rename("Bright_ti4")
        .updateMask(ee.Image.constant(int(detected)))
    )
    image = brightness.addBands(ee.Image.constant(confidence).rename("confidence"))
    result = firms.add_fire_band(image, min_confidence=1, mask_band="Bright_ti4")
    assert first_value(result.select("fire").unmask(255), "fire") == expected


@pytest.mark.ee
@pytest.mark.slow
def test_firms_counts_noaa20_real(ee_session: ModuleType) -> None:
    ee = ee_session

    region = ee.Geometry.Rectangle([34.5, -1.6, 34.7, -1.4])
    regions = ee.FeatureCollection([ee.Feature(region, {"site_id": "s1"})])
    rows = firms.firms_counts(
        regions, 2024, 2024, scale=375, source="noaa20"
    ).getInfo()["features"]
    [row] = rows
    props = row["properties"]
    assert (props["region_id"], props["year"]) == ("s1", 2024)
    assert props["fire_count"] > 0 and float(props["fire_count"]).is_integer()
