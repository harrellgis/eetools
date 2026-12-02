"""Pure tests for the retained dataset builders and pixel resampling."""

from unittest.mock import Mock, sentinel

import pytest

from eetools import utils
from eetools.constants import GMW_2020_COLLECTION, GMW_BAND, TERRACLIMATE_COLLECTION
from eetools.sensors.hydro import preprocessing as hydro
from eetools.sensors.terraclimate import preprocessing as terraclimate


def test_get_mangrove_extent_2020(monkeypatch: pytest.MonkeyPatch) -> None:
    ee = Mock()
    monkeypatch.setattr(hydro, "ee", ee)

    hydro.get_mangrove_extent_2020()

    ee.ImageCollection.assert_called_once_with(GMW_2020_COLLECTION)
    mosaic = ee.ImageCollection.return_value.mosaic.return_value
    mosaic.select.assert_called_once_with([GMW_BAND], ["mangrove"])


def test_get_terraclimate_collection(monkeypatch: pytest.MonkeyPatch) -> None:
    ee = Mock()
    ee.Date.side_effect = [sentinel.start_date, sentinel.end_date]
    validate = Mock()
    monkeypatch.setattr(terraclimate, "ee", ee)
    monkeypatch.setattr(terraclimate, "validate_collection_date_range", validate)

    result = terraclimate.get_terraclimate_collection(
        sentinel.aoi, "2000-01-01", "2001-01-01"
    )

    validate.assert_called_once_with(
        collection_id=TERRACLIMATE_COLLECTION,
        aoi=sentinel.aoi,
        start_date=sentinel.start_date,
        end_date=sentinel.end_date,
        sensor_label="TerraClimate",
    )
    ee.ImageCollection.assert_called_once_with(TERRACLIMATE_COLLECTION)
    filtered = ee.ImageCollection.return_value.filterDate.return_value
    filtered.map.assert_called_once_with(terraclimate.scale_terraclimate_image)
    assert result is filtered.map.return_value


def test_resample_pixel_resolution(monkeypatch: pytest.MonkeyPatch) -> None:
    ee = Mock()
    image = Mock()
    monkeypatch.setattr(utils, "ee", ee)

    utils.resample_pixel_resolution(image, output_resolution=60)

    ee.Reducer.mean.assert_called_once_with()
    image.reduceResolution.assert_called_once_with(
        reducer=ee.Reducer.mean.return_value, bestEffort=True, maxPixels=4096
    )
    image.resample.assert_called_once_with("bilinear")
    crs = image.projection.return_value.crs.return_value
    image.reduceResolution.return_value.reproject.assert_called_once_with(
        crs=crs, scale=60
    )
    image.resample.return_value.reproject.assert_called_once_with(crs=crs, scale=60)
