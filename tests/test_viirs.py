"""Tests for VIIRS nighttime lights and burned area."""

from collections.abc import Callable
from unittest.mock import Mock, call, patch

import ee
import pytest

from eetools.sensors.viirs import preprocessing as viirs


def _ntl_image(ee, quality_flag, snow_flag=0, ntl=42.0, gap_filled=40.0):
    return ee.Image.cat(
        [
            ee.Image.constant(ntl).toFloat().rename("DNB_BRDF_Corrected_NTL"),
            ee.Image.constant(gap_filled)
            .toFloat()
            .rename("Gap_Filled_DNB_BRDF_Corrected_NTL"),
            ee.Image.constant(quality_flag).toInt().rename("Mandatory_Quality_Flag"),
            ee.Image.constant(snow_flag).toInt().rename("Snow_Flag"),
        ]
    )


# --------------------------------------------------------------------------- #
# QA masking                                                                   #
# --------------------------------------------------------------------------- #


@pytest.mark.ee
@pytest.mark.parametrize(
    "quality_flag, kept", [(0, True), (1, True), (2, False), (255, False)]
)
def test_viirs_ntl_qa_quality_flag(ee_session, first_value, quality_flag, kept):
    from eetools.sensors.viirs.masking import mask_viirs_ntl_qa

    out = mask_viirs_ntl_qa(_ntl_image(ee_session, quality_flag))
    assert (first_value(out, "DNB_BRDF_Corrected_NTL") is not None) is kept


@pytest.mark.ee
def test_viirs_ntl_qa_persistent_only(ee_session, first_value):
    from eetools.sensors.viirs.masking import mask_viirs_ntl_qa

    # max_quality_flag=0 drops ephemeral lights (flag 1).
    out = mask_viirs_ntl_qa(_ntl_image(ee_session, 1), max_quality_flag=0)
    assert first_value(out, "DNB_BRDF_Corrected_NTL") is None


@pytest.mark.ee
def test_viirs_ntl_qa_snow(ee_session, first_value):
    from eetools.sensors.viirs.masking import mask_viirs_ntl_qa

    snowy = _ntl_image(ee_session, 0, snow_flag=1)
    assert first_value(mask_viirs_ntl_qa(snowy), "DNB_BRDF_Corrected_NTL") is None
    kept = mask_viirs_ntl_qa(snowy, mask_snow=False)
    assert first_value(kept, "DNB_BRDF_Corrected_NTL") == pytest.approx(42.0)


@pytest.mark.ee
def test_viirs_ntl_qa_leaves_gap_filled_band(ee_session, first_value):
    from eetools.sensors.viirs.masking import mask_viirs_ntl_qa

    out = mask_viirs_ntl_qa(_ntl_image(ee_session, 2))
    assert first_value(out, "DNB_BRDF_Corrected_NTL") is None
    assert first_value(out, "Gap_Filled_DNB_BRDF_Corrected_NTL") == pytest.approx(40.0)


# --------------------------------------------------------------------------- #
# Real-collection builder                                                      #
# --------------------------------------------------------------------------- #


@pytest.mark.ee
@pytest.mark.slow
def test_get_viirs_ntl_collection_real(ee_session):
    from eetools.constants import VIIRS_NTL_BANDS
    from eetools.sensors.viirs.preprocessing import get_viirs_ntl_collection

    nairobi = ee_session.Geometry.Rectangle([36.78, -1.32, 36.86, -1.26])
    col = get_viirs_ntl_collection(nairobi, "2024-06-04", "2024-06-11")
    assert col.size().getInfo() > 0
    first = ee_session.Image(col.first())
    assert first.bandNames().getInfo() == VIIRS_NTL_BANDS
    radiance = (
        col.select("Gap_Filled_DNB_BRDF_Corrected_NTL")
        .mean()
        .reduceRegion(ee_session.Reducer.mean(), nairobi, 500)
        .get("Gap_Filled_DNB_BRDF_Corrected_NTL")
        .getInfo()
    )
    assert radiance is not None and radiance > 1  # an urban core is lit


@pytest.mark.ee
@pytest.mark.slow
def test_get_viirs_ntl_collection_rejects_pre_mission(ee_session, small_aoi):
    from eetools.sensors.viirs.preprocessing import get_viirs_ntl_collection

    with pytest.raises(ValueError):
        get_viirs_ntl_collection(small_aoi, "2010-01-01", "2011-01-01")


# --------------------------------------------------------------------------- #
# VNP64A1 burned area                                                           #
# --------------------------------------------------------------------------- #


def test_get_viirs_burned_area_collection_builds_filtered_collection() -> None:
    aoi = Mock(spec=ee.Geometry)
    collection_id = "NASA/VIIRS/002/VNP64A1"
    start_date, end_date = "2024-01-01", "2025-01-01"
    with (
        patch.object(viirs, "ee") as mock_ee,
        patch.object(viirs, "validate_collection_date_range") as validate,
    ):
        start, end = Mock(spec=ee.Date), Mock(spec=ee.Date)
        mock_ee.Date.side_effect = [start, end]
        result = viirs.get_viirs_burned_area_collection(aoi, start_date, end_date)
        assert mock_ee.Date.call_args_list == [call(start_date), call(end_date)]
        validate.assert_called_once_with(
            collection_id=collection_id,
            aoi=aoi,
            start_date=start,
            end_date=end,
            sensor_label="VIIRS VNP64A1 burned area",
        )
        mock_ee.ImageCollection.assert_called_once_with(collection_id)
        collection = mock_ee.ImageCollection.return_value
        collection.filterDate.assert_called_once_with(start, end)
        filtered = collection.filterDate.return_value
        filtered.filterBounds.assert_called_once_with(aoi)
        select = filtered.filterBounds.return_value.select
        select.assert_called_once_with(
            ["Burn_Date", "Burn_Date_Uncertainty", "QA", "First_Day", "Last_Day"]
        )
        map_burned = select.return_value.map
        map_burned.assert_called_once()
        assert result is map_burned.return_value

    with patch.object(viirs, "add_modis_burned_band") as add_burned:
        image = Mock(spec=ee.Image)
        assert map_burned.call_args.args[0](image) is add_burned.return_value
        add_burned.assert_called_once_with(image, burn_date_band="Burn_Date")


@pytest.mark.ee
@pytest.mark.parametrize(
    "qa, burn_date, expected", [(3, 120, 1), (3, None, 0), (2, 120, None)]
)
def test_add_viirs_burned_band(
    first_value: Callable[[ee.Image, str], int | None],
    qa: int,
    burn_date: int | None,
    expected: int | None,
) -> None:
    from eetools.sensors.modis.masking import add_modis_burned_band

    burn = ee.Image.constant(burn_date or 0).toInt().rename("Burn_Date")
    if burn_date is None:
        burn = burn.updateMask(ee.Image.constant(0))
    image = burn.addBands(ee.Image.constant(qa).toInt().rename("QA"))
    out = add_modis_burned_band(image, burn_date_band="Burn_Date")
    assert first_value(out, "burned") == expected


@pytest.mark.ee
@pytest.mark.slow
def test_get_viirs_burned_area_collection_real(small_aoi: ee.Geometry) -> None:
    collection = viirs.get_viirs_burned_area_collection(
        small_aoi, "2024-01-01", "2025-01-01"
    )
    assert collection.size().getInfo() == 12
    first = ee.Image(collection.first())
    assert "burned" in first.bandNames().getInfo()
    burned_fraction = (
        first.select("burned")
        .reduceRegion(ee.Reducer.mean(), small_aoi, 500)
        .get("burned")
        .getInfo()
    )
    assert burned_fraction is not None and 0 <= burned_fraction <= 1
