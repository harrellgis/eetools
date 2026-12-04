"""Tests for VIIRS nighttime lights, burned area and phenology."""

from collections.abc import Callable
from unittest.mock import Mock, call, patch

import ee
import pytest

from eetools import constants
from eetools.sensors.modis import preprocessing as modis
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


# --------------------------------------------------------------------------- #
# VNP22Q2 phenology                                                            #
# --------------------------------------------------------------------------- #


def test_viirs_phenology_constants() -> None:
    assert constants.VIIRS_PHENOLOGY_COLLECTION == "NASA/VIIRS/002/VNP22Q2"
    assert constants.VIIRS_PHENOLOGY_BASE_YEAR == 2000
    assert constants.VIIRS_PHENOLOGY_DAYS_PER_YEAR == 366
    assert constants.VIIRS_PHENOLOGY_FILL == 32767
    expected_map = {
        f"{modis_phase}_{cycle}": f"{viirs_phase}_{cycle}"
        for cycle in (1, 2)
        for modis_phase, viirs_phase in (
            ("Greenup", "Onset_Greenness_Increase"),
            ("MidGreenup", "Date_Mid_Greenup_Phase"),
            ("Maturity", "Onset_Greenness_Maximum"),
            ("MidGreendown", "Date_Mid_Senescence_Phase"),
            ("Senescence", "Onset_Greenness_Decrease"),
            ("Dormancy", "Onset_Greenness_Minimum"),
        )
    }
    expected_bands = [
        "NumCycles",
        *(
            band
            for band in constants.MODIS_MCD12Q2_DATE_BANDS
            if band not in ("Peak_1", "Peak_2")
        ),
    ]
    assert expected_map == constants.VIIRS_PHENOLOGY_BAND_MAP
    assert expected_bands == constants.VIIRS_PHENOLOGY_DEFAULT_BANDS


@pytest.mark.parametrize(
    "bands, message", [([], "at least one band"), (["Peak_1"], "Peak_1")]
)
def test_get_vnp22q2_rejects_bad_bands(bands: list[str], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        viirs.get_vnp22q2(Mock(spec=ee.Geometry), 2022, 2022, bands)


def test_get_vnp22q2_one_image_per_year() -> None:
    aoi = Mock(spec=ee.Geometry)
    bands = ["MidGreenup_1"]
    with (
        patch.object(viirs, "ee") as mock_ee,
        patch.object(viirs, "validate_collection_year_range") as validate,
        patch.object(viirs, "_vnp22q2_year") as per_year,
    ):
        viirs.get_vnp22q2(aoi, 2021, 2022, bands)
    validate.assert_called_once_with(
        "NASA/VIIRS/002/VNP22Q2", aoi, 2021, 2022, "VIIRS VNP22Q2 phenology"
    )
    assert mock_ee.ImageCollection.call_args_list == [
        call("NASA/VIIRS/002/VNP22Q2"),
        call([per_year.return_value] * 2),
    ]
    source = mock_ee.ImageCollection.return_value.filterBounds
    source.assert_called_once_with(aoi)
    assert source.return_value.filterDate.call_args_list == [
        call("2021-01-01", "2022-01-01"),
        call("2022-01-01", "2023-01-01"),
    ]
    assert [c.args[1:] for c in per_year.call_args_list] == [
        (2021, bands),
        (2022, bands),
    ]


@pytest.mark.parametrize(
    "year, offset",
    [(2000, 0), (2020, 7320), (2021, 7686), (2022, 8052), (2024, 8784)],
)
def test_vnp22q2_offset_is_366_per_year(year: int, offset: int) -> None:
    # VIIRS GLSP User Guide C2, Table 1: offset -366 * (year - 2000), leap or not.
    assert viirs._vnp22q2_offset(year) == offset


@pytest.mark.ee
@pytest.mark.parametrize(
    "dates, masks, expected",
    [
        ([8053, 8052 + 400], [1, 0], (1, None, 1)),
        ([8052 + 140, 8052 + 400], [1, 1], (140, 400, 2)),
        ([8052 + 140, 8052 + 400], [0, 0], (None, None, 0)),
        ([8052 - 10, 32767], [1, 1], (-10, None, 1)),
    ],
)
def test_vnp22q2_year(
    first_value: Callable[[ee.Image, str], int | None],
    dates: list[int],
    masks: list[int],
    expected: tuple[int | None, int | None, int],
) -> None:
    image = (
        ee.Image.constant(dates)
        .toUint16()
        .rename(["Date_Mid_Greenup_Phase_1", "Date_Mid_Greenup_Phase_2"])
        .updateMask(ee.Image.constant(masks))
    )
    bands = ["MidGreenup_1", "MidGreenup_2", "NumCycles"]
    out = viirs._vnp22q2_year(image, 2022, bands)
    assert tuple(first_value(out, band) for band in bands) == expected
    assert out.bandNames().getInfo() == bands
    assert out.get("year").getInfo() == 2022
    assert out.get("system:time_start").getInfo() == 1640995200000


@pytest.mark.ee
@pytest.mark.slow
@pytest.mark.usefixtures("ee_session")
def test_get_vnp22q2_real() -> None:
    # Single-season Iowa cropland: a date-offset error shows as a shifted paired median.
    aoi = ee.Geometry.Rectangle([-93.75, 42.0, -93.5, 42.25])
    bands = ["MidGreenup_1"]
    viirs_doy = ee.Image(viirs.get_vnp22q2(aoi, 2022, 2022, bands).first())
    modis_doy = ee.Image(modis.get_mcd12q2(aoi, 2022, 2022, bands).first())
    paired = viirs_doy.subtract(modis_doy.reproject(viirs_doy.projection()))
    median = (
        paired.reduceRegion(ee.Reducer.median(), aoi, 500, maxPixels=1e9)
        .get("MidGreenup_1")
        .getInfo()
    )
    print(f"Median paired VIIRS - MODIS MidGreenup_1 (days): {median}")
    assert median is not None
    assert abs(median) <= 7
