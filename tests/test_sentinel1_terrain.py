"""Test Sentinel-1 radiometric terrain normalisation."""

import math
from collections.abc import Callable
from types import ModuleType
from typing import cast
from unittest.mock import Mock, patch

import ee
import pytest

from eetools.constants import S1_ANGLE_BAND, S1_GRD_COLLECTION
from eetools.sensors.sentinel1 import preprocessing


def _build(**kwargs):
    """Build a collection on mocks; return it with the mocked steps."""
    with (
        patch.object(preprocessing, "ee") as ee,
        patch.object(preprocessing, "validate_s1_grd_date_range"),
        patch.object(preprocessing, "mask_edges") as edges,
        patch.object(preprocessing, "apply_speckle_filter") as speckle,
        patch.object(preprocessing, "normalize_terrain") as normalize,
    ):
        col = ee.ImageCollection.return_value
        col.filterBounds.return_value = col.filterDate.return_value = col
        col.filter.return_value = col.select.return_value = col.map.return_value = col
        preprocessing.get_s1_grd_collection("AOI", "S", "E", **kwargs)
        image = Mock()
        if kwargs.get("apply_terrain_normalization"):
            result = col.map.call_args.args[0](image)
            assert result is normalize.return_value
    return col, image, edges, speckle, normalize


def test_terrain_is_off_by_default():
    col, _, edges, speckle, normalize = _build()
    col.select.assert_called_once_with(["VV", "VH"])
    assert [call.args[0] for call in col.map.call_args_list] == [edges, speckle]
    normalize.assert_not_called()


@pytest.mark.parametrize("use_edges", [True, False])
@pytest.mark.parametrize("use_speckle", [True, False])
def test_terrain_runs_last_on_the_source_scene(use_edges, use_speckle):
    _, image, edges, speckle, normalize = _build(
        apply_terrain_normalization=True,
        apply_edge_masking=use_edges,
        apply_speckle_filtering=use_speckle,
    )
    image.select.assert_called_once_with(["VV", "VH", S1_ANGLE_BAND])
    source = image.select.return_value
    source.select.assert_called_once_with(["VV", "VH"])
    expected = source.select.return_value
    for step, used in ((edges, use_edges), (speckle, use_speckle)):
        if used:
            step.assert_called_once_with(expected)
            expected = step.return_value
        else:
            step.assert_not_called()
    source.addBands.assert_called_once_with(expected, None, True)
    normalize.assert_called_once_with(source.addBands.return_value, elevation=None)


def test_terrain_elevation_reaches_normalization() -> None:
    elevation = Mock()
    _, image, _, _, normalize = _build(
        apply_terrain_normalization=True, terrain_elevation=elevation
    )
    normalize.assert_called_once_with(
        image.select.return_value.addBands.return_value, elevation=elevation
    )


def test_terrain_elevation_requires_normalization() -> None:
    with patch.object(preprocessing, "validate_s1_grd_date_range") as validate:
        with pytest.raises(ValueError, match="apply_terrain_normalization"):
            preprocessing.get_s1_grd_collection(
                "AOI", "S", "E", terrain_elevation=Mock()
            )
        validate.assert_not_called()


@pytest.mark.ee
@pytest.mark.parametrize(
    "heading, expected", [(-12.0, 258.0), (192.0, 102.0), (-168.0, 102.0)]
)
def test_sensor_azimuth(
    ee_session: ModuleType, heading: float, expected: float
) -> None:
    from eetools.sensors.sentinel1.terrain import _sensor_azimuth

    image = ee_session.Image.constant(0).set("platformHeading", heading)
    assert _sensor_azimuth(image).getInfo() == pytest.approx(expected, abs=1e-9)


@pytest.mark.ee
@pytest.mark.slow
def test_terrain_with_missing_heading(ee_session: ModuleType) -> None:
    from eetools.sensors.sentinel1.terrain import _sensor_azimuth, normalize_terrain

    image = ee_session.Image(
        S1_GRD_COLLECTION
        + "/S1A_IW_GRDH_1SDV_20230828T155631_20230828T155656_050077_0606A8_B4F8"
    )
    box = image.geometry().centroid(1).buffer(100).bounds()
    stats = (
        normalize_terrain(image)
        .select(["VV", "VH"])
        .reduceRegion(reducer=ee.Reducer.mean(), geometry=box, scale=10)
    )
    # Never None: the dictionary is built here.
    out = cast(
        dict,
        ee.Dictionary(
            {
                "has_heading": image.propertyNames().contains("platformHeading"),
                "azimuth": _sensor_azimuth(image),
                "stats": stats,
            }
        ).getInfo(),
    )
    assert not out["has_heading"]
    assert out["azimuth"] == pytest.approx((-11.967 - 90) % 360, abs=0.1)
    assert out["stats"]["VV"] is not None
    assert out["stats"]["VH"] is not None


@pytest.mark.ee
def test_normalize_terrain_on_facing_plane(
    ee_session: ModuleType, point: ee.Geometry, first_value: Callable[..., float | None]
) -> None:
    from eetools.sensors.sentinel1.terrain import normalize_terrain

    # UTM 37S, metre pixels with rows increasing southward.
    proj = ee_session.Projection("EPSG:32737", [1, 0, 255000, 0, -1, 9624000])
    xy = ee.Image.pixelCoordinates(proj)
    aspect = math.radians(103)
    plane = (
        xy.select("y")
        .multiply(math.cos(aspect))
        .subtract(xy.select("x").multiply(math.sin(aspect)))
        .multiply(math.tan(math.radians(15)))
        .rename("elevation")
        .setDefaultProjection(proj)
        .clip(point.buffer(100).bounds())
    )
    image = ee.Image(
        ee.Image.constant([-10, 39])
        .rename(["VV", S1_ANGLE_BAND])
        .setDefaultProjection(proj)
        .set("platformHeading", 193)
    )
    corrected = normalize_terrain(image, elevation=plane)
    delta = corrected.subtract(image.select("VV"))
    assert first_value(delta, "VV") == pytest.approx(-1.503, abs=0.02)
    outside = corrected.reduceRegion(
        reducer=ee.Reducer.first(), geometry=ee.Geometry.Point([36.81, -3.4]), scale=1
    )
    assert outside.get("VV").getInfo() is None


@pytest.mark.ee
@pytest.mark.parametrize(
    "slope, aspect, expected",
    [
        (0, 0, 1.095),
        (15, 103, -1.503),
        (15, 283, 3.399),
        (15, 193, 1.095),
        (45, 103, None),
        (55, 283, None),
        (39, 103, None),
        (51, 283, None),
    ],
    ids=[
        "flat",
        "facing",
        "away",
        "side-on",
        "layover",
        "shadow",
        "layover-limit",
        "shadow-limit",
    ],
)
def test_terrain_correction_matches_paper(
    ee_session, first_value, slope, aspect, expected
):
    from eetools.sensors.sentinel1.terrain import _terrain_correction_db

    theta, slope, aspect, azimuth = (
        ee_session.Image.constant(v).toDouble().rename(S1_ANGLE_BAND)
        for v in (39, slope, aspect, 103)
    )
    correction = _terrain_correction_db(theta, slope, aspect, azimuth)
    value = first_value(correction, S1_ANGLE_BAND)
    assert value == (None if expected is None else pytest.approx(expected, abs=0.01))


@pytest.mark.ee
@pytest.mark.slow
@pytest.mark.parametrize("orbit_pass", ["ASCENDING", "DESCENDING"])
def test_terrain_reduces_slope_effect_at_innsbruck(ee_session, orbit_pass):
    from eetools.sensors.dem.preprocessing import get_terrain
    from eetools.sensors.sentinel1.terrain import _sensor_azimuth
    from eetools.sensors.sentinel1.timescan import build_s1_timescan

    ee = ee_session
    # North of Innsbruck: single scenes of both passes cover the whole box.
    box = ee.Geometry.Point([11.45, 47.35]).buffer(10_000).bounds()
    raw = (
        ee.ImageCollection(S1_GRD_COLLECTION)
        .filterDate("2016-08-01", "2016-09-01")
        .filter(ee.Filter.contains(".geo", box))
        .filter(ee.Filter.eq("instrumentMode", "IW"))
        .filter(ee.Filter.eq("orbitProperties_pass", orbit_pass))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VH"))
    )
    start = ee.Date(raw.first().get("system:time_start"))
    before, after = (
        preprocessing.get_s1_grd_collection(
            box,
            start,
            start.advance(1, "second"),
            orbit_pass=orbit_pass,
            apply_terrain_normalization=flag,
        ).first()
        for flag in (False, True)
    )

    terrain = get_terrain(add_elevation=False)
    slope, aspect = terrain.select("slope"), terrain.select("aspect")
    vv_before, vv_after = before.select("VV"), after.select("VV")
    steep = slope.gte(10).And(slope.lte(30)).And(vv_before.mask()).And(vv_after.mask())
    east = steep.And(aspect.gte(45)).And(aspect.lte(135))
    west = steep.And(aspect.gte(225)).And(aspect.lte(315))
    azimuth = _sensor_azimuth(raw.first())
    relative = aspect.subtract(azimuth).add(540).mod(360).subtract(180)
    side_a = steep.And(relative.subtract(90).abs().lte(30))
    side_b = steep.And(relative.add(90).abs().lte(30))
    flat_kept = (
        vv_after.mask().unmask(0, False).updateMask(slope.lt(5).And(vv_before.mask()))
    )
    stats = ee.Image.cat(
        vv_before.updateMask(east).rename("east_before"),
        vv_before.updateMask(west).rename("west_before"),
        vv_after.updateMask(east).rename("east_after"),
        vv_after.updateMask(west).rename("west_after"),
        vv_before.updateMask(side_a).rename("side_a_before"),
        vv_before.updateMask(side_b).rename("side_b_before"),
        vv_after.updateMask(side_a).rename("side_a_after"),
        vv_after.updateMask(side_b).rename("side_b_after"),
        flat_kept.rename("flat_kept"),
        build_s1_timescan(ee.ImageCollection([after])).select("VV_mean"),
    ).reduceRegion(
        ee.Reducer.mean(), box, scale=30, crs="EPSG:32632", tileScale=4, maxPixels=1e7
    )
    # Never None: the dictionary is built here.
    out = cast(
        dict,
        ee.Dictionary(
            {
                "bands": after.bandNames(),
                "time": after.get("system:time_start"),
                "stats": stats,
            }
        ).getInfo(),
    )

    print(orbit_pass, out)
    assert out["bands"] == ["VV", "VH"]
    assert out["time"] is not None
    stats = out["stats"]
    gap_before = abs(stats["east_before"] - stats["west_before"])
    gap_after = abs(stats["east_after"] - stats["west_after"])
    assert gap_after <= gap_before / 2
    side_gap_before = abs(stats["side_a_before"] - stats["side_b_before"])
    side_gap_after = abs(stats["side_a_after"] - stats["side_b_after"])
    # 0.33.0's angle-band azimuth grows this gap by 1.4-2.7 dB here; see specs/208-s1-terrain-dem/review.md.
    assert side_gap_after <= side_gap_before + 0.5
    assert stats["flat_kept"] >= 0.99
    assert stats["VV_mean"] is not None
