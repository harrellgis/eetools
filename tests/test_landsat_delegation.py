"""Pure tests: the Landsat 8 builders delegate to the generic Landsat path."""

from unittest.mock import Mock, sentinel

import pytest

from eetools.constants import L8_BAND_MAP, L8_BANDS, L8_CLOUD_FILTER, L8_SR_COLLECTION
from eetools.sensors.landsat import masking, preprocessing


def test_process_l8_image_delegates(monkeypatch: pytest.MonkeyPatch) -> None:
    process = Mock()
    monkeypatch.setattr(preprocessing, "process_landsat_image", process)
    result = preprocessing.process_l8_image(sentinel.image, ["NDVI"], ("water",))
    assert result is process.return_value
    process.assert_called_once_with(
        sentinel.image, L8_BANDS, L8_BAND_MAP, indices=["NDVI"], domains=("water",)
    )


def test_get_l8_sr_collection_delegates(monkeypatch: pytest.MonkeyPatch) -> None:
    get_collection = Mock()
    monkeypatch.setattr(preprocessing, "get_landsat_sr_collection", get_collection)
    result = preprocessing.get_l8_sr_collection(
        sentinel.aoi, sentinel.start, sentinel.end, False, ["NDVI"], ("water",)
    )
    assert result is get_collection.return_value
    get_collection.assert_called_once_with(
        sentinel.aoi,
        sentinel.start,
        sentinel.end,
        collection_id=L8_SR_COLLECTION,
        source_bands=L8_BANDS,
        band_map=L8_BAND_MAP,
        sensor_label="Landsat 8 SR imagery",
        apply_water_masking=False,
        indices=["NDVI"],
        domains=("water",),
    )


def test_build_cloudfree_l8sr_col_delegates(monkeypatch: pytest.MonkeyPatch) -> None:
    build = Mock()
    monkeypatch.setattr(masking, "build_cloudfree_landsat_col", build)
    result = masking.build_cloudfree_l8sr_col(
        sentinel.aoi, sentinel.start, sentinel.end
    )
    assert result is build.return_value
    build.assert_called_once_with(
        sentinel.aoi, sentinel.start, sentinel.end, L8_SR_COLLECTION, L8_CLOUD_FILTER
    )
