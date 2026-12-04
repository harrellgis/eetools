"""Test Sentinel-2 cloud-mask methods and mask buffering."""

from unittest.mock import Mock, patch

import ee
import pytest

from eetools.constants import (
    CS_PLUS_BAND,
    CS_PLUS_BANDS,
    CS_PLUS_THRESH,
    S2_CLOUD_MASK_METHODS,
    S2_CLOUD_PROB_COLLECTION,
    S2_CLOUD_SCORE_PLUS_COLLECTION,
    S2_DEFAULT_CLOUD_MASK,
)
from eetools.sensors.sentinel import masking, preprocessing


def test_default_is_cloud_score_plus():
    assert S2_DEFAULT_CLOUD_MASK == "cloud_score_plus"
    assert S2_DEFAULT_CLOUD_MASK in S2_CLOUD_MASK_METHODS
    assert "s2cloudless" in S2_CLOUD_MASK_METHODS
    assert CS_PLUS_BAND in CS_PLUS_BANDS
    assert 0 <= CS_PLUS_THRESH <= 1


@pytest.mark.parametrize(
    "kwargs, match",
    [
        ({"cloud_mask": "qa60"}, "Unknown cloud_mask"),
        ({"cloud_mask": "cloud_score_plus", "cs_band": "probability"}, "band"),
        ({"cloud_mask": "cloud_score_plus", "cs_threshold": 60}, r"\[0, 1\]"),
        ({"cloud_mask": "cloud_score_plus", "cs_threshold": -0.1}, r"\[0, 1\]"),
    ],
)
def test_validate_rejects_bad_args(kwargs, match):
    with pytest.raises(ValueError, match=match):
        masking.validate_s2_cloud_mask_args(**kwargs)


def test_validate_ignores_cs_args_for_s2cloudless():
    masking.validate_s2_cloud_mask_args("s2cloudless", "bogus", 99)


@pytest.mark.parametrize("cs_band", CS_PLUS_BANDS)
def test_validate_accepts_cs_bands(cs_band):
    masking.validate_s2_cloud_mask_args("cloud_score_plus", cs_band, 0.5)


@pytest.mark.parametrize(
    "fn, collection_id, prop",
    [
        (masking.get_s2_sr_cs_col, S2_CLOUD_SCORE_PLUS_COLLECTION, "cloud_score_plus"),
        (masking.get_s2_sr_cld_col, S2_CLOUD_PROB_COLLECTION, "s2cloudless"),
    ],
)
def test_join_uses_matching_collection_and_property(fn, collection_id, prop):
    with patch.object(masking, "ee") as mock_ee:
        fn("AOI", "S", "E")
    mock_ee.ImageCollection.assert_any_call(collection_id)
    mock_ee.Join.saveFirst.assert_called_once_with(prop)
    mock_ee.Filter.equals.assert_called_once_with(
        leftField="system:index", rightField="system:index"
    )


def test_build_bad_method_raises_before_graph():
    with (
        patch.object(masking, "get_s2_sr_cs_col") as cs,
        patch.object(masking, "get_s2_sr_cld_col") as cld,
        pytest.raises(ValueError),
    ):
        masking.build_cloudfree_s2sr_col("AOI", "S", "E", cloud_mask="nope")
    cs.assert_not_called()
    cld.assert_not_called()


def test_get_s2_sr_collection_validates_before_date_check():
    with (
        patch.object(preprocessing, "validate_s2_sr_date_range") as dates,
        pytest.raises(ValueError, match="cs_threshold"),
    ):
        preprocessing.get_s2_sr_collection("AOI", "S", "E", cs_threshold=1.5)
    dates.assert_not_called()


def test_get_s2_sr_collection_passes_s2cloudless():
    with (
        patch.object(preprocessing, "validate_s2_sr_date_range"),
        patch.object(preprocessing, "build_cloudfree_s2sr_col") as build,
    ):
        preprocessing.get_s2_sr_collection(
            "AOI", "S", "E", apply_water_masking=False, cloud_mask="s2cloudless"
        )
    assert build.call_args.kwargs["cloud_mask"] == "s2cloudless"


JOINS = [("cloud_score_plus", "get_s2_sr_cs_col"), ("s2cloudless", "get_s2_sr_cld_col")]


def _build_callbacks(cloud_mask: str, join_name: str, buffer_m: float) -> list:
    with patch.object(masking, join_name) as join:
        collection = join.return_value
        collection.map.return_value = collection
        masking.build_cloudfree_s2sr_col(
            "AOI", "S", "E", cloud_mask=cloud_mask, cloud_buffer_m=buffer_m
        )
    return [call.args[0] for call in collection.map.call_args_list]


@pytest.mark.parametrize("cloud_mask, join_name", JOINS)
def test_build_zero_buffer_adds_no_step(cloud_mask: str, join_name: str) -> None:
    callbacks = _build_callbacks(cloud_mask, join_name, 0)
    assert len(callbacks) == 2
    assert callbacks[-1] is masking.apply_cld_shdw_mask


@pytest.mark.parametrize("cloud_mask, join_name", JOINS)
def test_build_buffers_cloud_mask(cloud_mask: str, join_name: str) -> None:
    callbacks = _build_callbacks(cloud_mask, join_name, 100)
    assert len(callbacks) == 3
    assert callbacks[-1] is masking.apply_cld_shdw_mask
    image = Mock()
    with patch.object(masking, "ee") as mock_ee:
        assert callbacks[1](image) is mock_ee.Image.return_value
    cloudmask = image.select.return_value
    image.select.assert_called_once_with("cloudmask")
    cloudmask.focalMax.assert_called_once_with(100, units="meters")
    cloudmask.focalMax.return_value.updateMask.assert_called_once_with(
        cloudmask.mask.return_value
    )
    image.addBands.assert_called_once_with(
        cloudmask.focalMax.return_value.updateMask.return_value, overwrite=True
    )


@pytest.mark.parametrize("cloud_mask", S2_CLOUD_MASK_METHODS)
def test_build_rejects_negative_buffer_before_graph(cloud_mask: str) -> None:
    with (
        patch.object(masking, "get_s2_sr_cs_col") as cs,
        patch.object(masking, "get_s2_sr_cld_col") as cld,
        pytest.raises(ValueError, match="cloud_buffer_m"),
    ):
        masking.build_cloudfree_s2sr_col(
            "AOI", "S", "E", cloud_mask=cloud_mask, cloud_buffer_m=-1
        )
    cs.assert_not_called()
    cld.assert_not_called()


@pytest.mark.parametrize("cloud_mask", S2_CLOUD_MASK_METHODS)
def test_get_s2_sr_collection_rejects_negative_buffer_before_date_check(
    cloud_mask: str,
) -> None:
    with (
        patch.object(preprocessing, "validate_s2_sr_date_range") as dates,
        pytest.raises(ValueError, match="cloud_buffer_m"),
    ):
        preprocessing.get_s2_sr_collection(
            "AOI", "S", "E", cloud_mask=cloud_mask, cloud_buffer_m=-1
        )
    dates.assert_not_called()


def test_get_s2_sr_collection_forwards_cloud_buffer() -> None:
    with (
        patch.object(preprocessing, "validate_s2_sr_date_range"),
        patch.object(preprocessing, "build_cloudfree_s2sr_col") as build,
    ):
        preprocessing.get_s2_sr_collection(
            "AOI", "S", "E", apply_water_masking=False, cloud_buffer_m=100
        )
    assert build.call_args.kwargs["cloud_buffer_m"] == 100


@pytest.mark.ee
@pytest.mark.usefixtures("ee_session")
def test_buffer_cloud_mask_dilates_across_meridian() -> None:
    cloudmask = ee.Image.pixelLonLat().select("longitude").lt(36.8).rename("cloudmask")
    buffered = masking.buffer_cloud_mask(cloudmask, 100)

    for longitude, expected in [(36.80045, 1), (36.8027, 0)]:
        value = (
            buffered.reduceRegion(
                reducer=ee.Reducer.first(),
                geometry=ee.Geometry.Point([longitude, -3.4]),
                scale=10,
            )
            .get("cloudmask")
            .getInfo()
        )
        assert value == expected


@pytest.mark.ee
@pytest.mark.usefixtures("ee_session")
def test_buffer_cloud_mask_keeps_missing_scores_masked() -> None:
    longitude = ee.Image.pixelLonLat().select("longitude")
    missing = longitude.gte(36.8).And(longitude.lt(36.8002))
    cloudmask = ee.Image.constant(0).rename("cloudmask").updateMask(missing.Not())
    buffered = masking.buffer_cloud_mask(cloudmask, 100)

    value = (
        buffered.reduceRegion(
            reducer=ee.Reducer.first(),
            geometry=ee.Geometry.Point([36.8001, -3.4]),
            scale=10,
        )
        .get("cloudmask")
        .getInfo()
    )
    assert value is None


@pytest.mark.parametrize("water_buffer_m", [0, 30])
def test_get_s2_sr_collection_buffers_water_mask(water_buffer_m: float) -> None:
    with (
        patch.object(preprocessing, "validate_s2_sr_date_range"),
        patch.object(preprocessing, "build_cloudfree_s2sr_col") as build,
        patch.object(preprocessing, "build_s2_non_water_mask") as build_water,
        patch.object(preprocessing, "apply_water_mask") as apply_water,
    ):
        processed = build.return_value.map.return_value
        non_water_mask = build_water.return_value
        preprocessing.get_s2_sr_collection(
            "AOI", "S", "E", water_buffer_m=water_buffer_m
        )

        build_water.assert_called_once_with(processed)
        if water_buffer_m > 0:
            non_water_mask.focalMin.assert_called_once_with(
                water_buffer_m, units="meters"
            )
            expected_mask = non_water_mask.focalMin.return_value
        else:
            non_water_mask.focalMin.assert_not_called()
            expected_mask = non_water_mask
        image = Mock()
        processed.map.call_args.args[0](image)
        apply_water.assert_called_once_with(image, expected_mask)


def test_get_s2_sr_collection_ignores_buffer_without_water_masking() -> None:
    with (
        patch.object(preprocessing, "validate_s2_sr_date_range"),
        patch.object(preprocessing, "build_cloudfree_s2sr_col") as build,
        patch.object(preprocessing, "build_s2_non_water_mask") as build_water,
    ):
        result = preprocessing.get_s2_sr_collection(
            "AOI", "S", "E", apply_water_masking=False, water_buffer_m=30
        )

    build_water.assert_not_called()
    assert result is build.return_value.map.return_value


def test_get_s2_sr_collection_rejects_negative_water_buffer_before_date_check() -> None:
    with (
        patch.object(preprocessing, "validate_s2_sr_date_range") as dates,
        pytest.raises(ValueError, match="water_buffer_m"),
    ):
        preprocessing.get_s2_sr_collection("AOI", "S", "E", water_buffer_m=-1)
    dates.assert_not_called()
