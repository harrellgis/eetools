"""Test Sentinel-1 radiometric terrain normalisation."""

from unittest.mock import Mock, patch

import pytest

from eetools.constants import S1_ANGLE_BAND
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
    normalize.assert_called_once_with(source.addBands.return_value)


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
    ],
    ids=["flat", "facing", "away", "side-on", "layover", "shadow"],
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
