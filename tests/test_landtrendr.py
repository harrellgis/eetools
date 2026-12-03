"""Tests for the LandTrendr subpackage.

resolve_run_params is pure Python. The medoid/harmonization/orientation building blocks
are checked deterministically on synthetic constant images. The end-to-end builder, run,
and output parsers hit the real Landsat archive and are marked slow.
"""

from types import ModuleType
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock

import pytest

if TYPE_CHECKING:
    import ee


# --------------------------------------------------------------------------- #
# Pure (no Earth Engine)
# --------------------------------------------------------------------------- #
def test_resolve_run_params_merges_over_defaults():
    from eetools.constants import LANDTRENDR_DEFAULT_RUN_PARAMS
    from eetools.landtrendr.segmentation import resolve_run_params

    out = resolve_run_params({"maxSegments": 8, "pvalThreshold": 0.1})
    assert out["maxSegments"] == 8  # overridden
    assert out["pvalThreshold"] == 0.1  # overridden
    assert out["minObservationsNeeded"] == 6  # default retained
    # The defaults dict itself is not mutated.
    assert LANDTRENDR_DEFAULT_RUN_PARAMS["maxSegments"] == 6


def test_resolve_run_params_none_returns_defaults():
    from eetools.constants import LANDTRENDR_DEFAULT_RUN_PARAMS
    from eetools.landtrendr.segmentation import resolve_run_params

    assert resolve_run_params() == LANDTRENDR_DEFAULT_RUN_PARAMS


def test_build_landtrendr_collection_rejects_reversed_years():
    from eetools.landtrendr.collection import build_landtrendr_collection

    with pytest.raises(ValueError, match="must not exceed"):
        build_landtrendr_collection(aoi=None, start_year=2017, end_year=2008)


def test_build_landtrendr_collection_rejects_ftv_equal_to_seg_index():
    from eetools.landtrendr.collection import build_landtrendr_collection

    with pytest.raises(ValueError, match="must not repeat"):
        build_landtrendr_collection(
            aoi=None,
            start_year=2008,
            end_year=2017,
            segmentation_index="NBR",
            ftv_indices=["NBR"],
        )


@pytest.mark.parametrize(
    ("start_day", "end_day", "expected"),
    [
        ("01-01", "12-31", ("2020-01-01", "2021-01-01")),
        ("06-01", "06-01", ("2020-06-01", "2020-06-02")),
        ("11-01", "03-31", ("2020-11-01", "2021-04-01")),
    ],
)
def test_growing_season_range_end_is_inclusive(
    monkeypatch, start_day, end_day, expected
):
    from eetools.landtrendr import collection

    monkeypatch.setattr(collection.ee, "Date", lambda iso: iso)
    assert collection._growing_season_range(2020, start_day, end_day) == expected


def test_natural_index_rejects_unknown_index():
    from eetools.landtrendr.collection import _natural_index

    # Validation happens (pure) before any EE op, so a None composite never gets touched.
    with pytest.raises(ValueError, match="Unknown index"):
        _natural_index(None, "NOPE")


def test_segmentation_band_rejects_red_edge_index():
    from eetools.landtrendr.collection import _segmentation_band

    # CIred_edge/NDRE need 'red_edge', which the Landsat common bands cannot provide.
    with pytest.raises(ValueError, match="requires band_map key"):
        _segmentation_band(None, "CIred_edge")


@pytest.mark.parametrize(("index", "dist_dir"), [("BSI", 1), ("NBR", -1)])
def test_build_landtrendr_collection_sets_dist_dir(
    monkeypatch: pytest.MonkeyPatch, index: str, dist_dir: int
) -> None:
    from eetools.landtrendr import collection

    ee_mock = MagicMock()
    monkeypatch.setattr(collection, "ee", ee_mock)
    monkeypatch.setattr(collection, "build_annual_composite", MagicMock())
    monkeypatch.setattr(collection, "_segmentation_band", MagicMock())
    monkeypatch.setattr(collection, "_natural_index", MagicMock())

    collection.build_landtrendr_collection(MagicMock(), 2020, 2020, index)

    sort = ee_mock.ImageCollection.return_value.sort
    sort.assert_called_once_with("system:time_start")
    sort.return_value.set.assert_called_once_with("dist_dir", dist_dir)


def test_run_landtrendr_copies_dist_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    from eetools.landtrendr import segmentation

    ee_mock = MagicMock()
    monkeypatch.setattr(segmentation, "ee", ee_mock)
    annual_collection = MagicMock()
    lt = ee_mock.Algorithms.TemporalSegmentation.LandTrendr.return_value

    segmentation.run_landtrendr(annual_collection)

    lt.copyProperties.assert_called_once_with(annual_collection, ["dist_dir"])


def test_resolve_dist_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    from eetools.landtrendr import outputs

    ee_mock = MagicMock()
    lt_mock = MagicMock()
    monkeypatch.setattr(outputs, "ee", ee_mock)

    assert outputs._resolve_dist_dir(lt_mock, 1) == 1
    lt_mock.get.assert_not_called()

    assert outputs._resolve_dist_dir(lt_mock, None) is ee_mock.Number.return_value
    lt_mock.get.assert_called_with("dist_dir")
    value = lt_mock.get.return_value
    ee_mock.Algorithms.If.assert_called_once_with(value, value, -1)
    ee_mock.Number.assert_called_once_with(ee_mock.Algorithms.If.return_value)


# --------------------------------------------------------------------------- #
# Building blocks (synthetic constant images)
# --------------------------------------------------------------------------- #
@pytest.mark.ee
def test_build_landtrendr_collection_bsi_dist_dir(
    ee_session: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    from eetools.constants import LANDTRENDR_COMMON_BANDS
    from eetools.landtrendr import collection

    composite = ee_session.Image.constant([1, 2, 3, 4, 5, 6]).rename(
        LANDTRENDR_COMMON_BANDS
    )
    composite = composite.set(
        "system:time_start", ee_session.Date("2020-08-01").millis()
    )
    monkeypatch.setattr(
        collection, "build_annual_composite", MagicMock(return_value=composite)
    )

    annual_collection = collection.build_landtrendr_collection(
        ee_session.Geometry.Point([0, 0]), 2020, 2020, segmentation_index="BSI"
    )

    assert annual_collection.get("dist_dir").getInfo() == 1


@pytest.mark.ee
@pytest.mark.parametrize("dist_dir", [1, None])
def test_run_landtrendr_dist_dir_property(
    ee_session: ModuleType, monkeypatch: pytest.MonkeyPatch, dist_dir: int | None
) -> None:
    from eetools.landtrendr.segmentation import run_landtrendr

    image = ee_session.Image.constant(0)
    annual_collection = ee_session.ImageCollection([image])
    if dist_dir is not None:
        annual_collection = ee_session.ImageCollection(
            annual_collection.set("dist_dir", dist_dir)
        )
    monkeypatch.setattr(
        ee_session.Algorithms.TemporalSegmentation,
        "LandTrendr",
        MagicMock(return_value=image),
    )

    assert run_landtrendr(annual_collection).get("dist_dir").getInfo() == dist_dir


def _fake_lt(ee_session, dist_dir_property):
    """LandTrendr-shaped image: loss-positive 0.1 -> 0.5 -> 0.2 over 2000-2002, all vertices."""
    from eetools.constants import LANDTRENDR_DIST_DIR_PROPERTY

    lt = (
        ee_session.Image(
            ee_session.Array(
                [[2000, 2001, 2002], [0.1, 0.5, 0.2], [0.1, 0.5, 0.2], [1, 1, 1]]
            )
        )
        .rename("LandTrendr")
        .addBands(ee_session.Image.constant(0.1).rename("rmse"))
    )
    if dist_dir_property is None:
        return lt
    return ee_session.Image(lt.set(LANDTRENDR_DIST_DIR_PROPERTY, dist_dir_property))


@pytest.mark.ee
@pytest.mark.parametrize(
    ("dist_dir_property", "dist_dir", "expected"),
    [(1, None, 0.4), (None, None, -0.4), (1, -1, -0.4)],
)
def test_get_segment_data_dist_dir(
    ee_session: ModuleType,
    point: "ee.Geometry",
    dist_dir_property: int | None,
    dist_dir: int | None,
    expected: float,
) -> None:
    from eetools.landtrendr.outputs import get_segment_data

    lt = _fake_lt(ee_session, dist_dir_property)
    segment_data = get_segment_data(lt, dist_dir).rename("segments")
    pixel = segment_data.reduceRegion(ee_session.Reducer.first(), point, 1)
    # The constant image covers the reduction region.
    segments = cast(list[list[float]], pixel.get("segments").getInfo())
    assert segments[4][0] == pytest.approx(expected)


@pytest.mark.ee
@pytest.mark.parametrize("dist_dir_property", [1, None])
@pytest.mark.parametrize(
    "case", [("loss", 2001, 0.4), ("gain", 2002, 0.3)], ids=["loss", "gain"]
)
def test_get_change_map_dist_dir_loss_is_loss_positive_rise(
    ee_session, first_value, dist_dir_property, case
):
    from eetools.landtrendr.outputs import get_change_map

    # The loss-positive series rises (loss) then falls (gain), whatever the index's
    # natural direction (BSI: +1, NBR/absent: -1).
    delta, yod, mag = case
    lt = _fake_lt(ee_session, dist_dir_property)
    change = get_change_map(
        lt, {"delta": delta, "mmu": {"checked": False, "value": 11}}
    )
    assert first_value(change, "yod") == yod
    assert first_value(change, "mag") == pytest.approx(mag)


@pytest.mark.ee
def test_medoid_composite_picks_median_closest(ee_session, first_value):
    from eetools.landtrendr.collection import medoid_composite

    # toFloat() so all three constant images share one band type (real imagery is
    # uniformly typed; mixed ee.Image.constant widths would break qualityMosaic).
    col = ee_session.ImageCollection(
        [ee_session.Image.constant(v).rename("x").toFloat() for v in (1, 5, 100)]
    )
    out = medoid_composite(col, ["x"])
    # median is 5; the observation closest to it (value 5) wins.
    assert first_value(out, "x") == pytest.approx(5)


@pytest.mark.ee
def test_medoid_composite_empty_collection_returns_masked_bands(ee_session):
    from eetools.constants import LANDTRENDR_COMMON_BANDS
    from eetools.landtrendr.collection import medoid_composite

    # A year with zero scenes after filtering: the guard returns a fully-masked image with
    # the requested band names (not a 0-band image that would crash the next .select).
    empty = ee_session.ImageCollection([])
    out = medoid_composite(empty, LANDTRENDR_COMMON_BANDS)
    assert out.bandNames().getInfo() == LANDTRENDR_COMMON_BANDS
    # Downstream index math over the common bands still builds without error...
    from eetools.landtrendr.collection import _segmentation_band

    seg = _segmentation_band(out, "NBR")
    assert seg.bandNames().getInfo() == ["NBR"]
    # ...and every pixel is masked, so the year contributes nothing to the series.
    masked_count = (
        out.select("BLUE")
        .mask()
        .reduceRegion(
            reducer=ee_session.Reducer.sum(),
            geometry=ee_session.Geometry.Point([0, 0]).buffer(30),
            scale=30,
        )
        .get("BLUE")
        .getInfo()
    )
    assert masked_count == 0


@pytest.mark.ee
def test_medoid_composite_tolerates_mismatched_band_types(ee_session, first_value):
    from eetools.constants import LANDTRENDR_COMMON_BANDS
    from eetools.landtrendr.collection import medoid_composite

    # Reproduce the multi-sensor case: the same band carries DIFFERENT bounded float types
    # across scenes (a TM/ETM+ scaled scene vs a Roy-harmonized OLI scene), which makes the
    # median()/qualityMosaic reductions reject the collection as non-homogeneous unless
    # medoid_composite casts to a uniform type first.
    raw = (
        ee_session.Image.constant([1000, 2000, 3000, 4000, 5000, 6000])
        .toInt16()
        .rename(LANDTRENDR_COMMON_BANDS)
    )
    tm = raw.multiply(0.0000275).add(-0.2)  # scaled reflectance (one bounded range)
    oli = tm.subtract(-0.0095).divide(0.9785)  # Roy-like transform (a different range)
    col = ee_session.ImageCollection([tm, oli])

    out = medoid_composite(col, LANDTRENDR_COMMON_BANDS)
    assert out.bandNames().getInfo() == LANDTRENDR_COMMON_BANDS
    # Evaluating forces the reduction that used to raise the homogeneity error.
    blue = first_value(out, "BLUE")
    assert blue is not None


@pytest.mark.ee
def test_harmonize_oli_to_etm_matches_roy_formula(ee_session, first_value):
    from eetools.constants import (
        LANDTRENDR_COMMON_BANDS,
        ROY_OLI_TO_ETM_INTERCEPTS,
        ROY_OLI_TO_ETM_SLOPES,
    )
    from eetools.landtrendr.collection import _harmonize_oli_to_etm

    vals = [0.10, 0.20, 0.30, 0.40, 0.50, 0.60]
    img = ee_session.Image.constant(vals).rename(LANDTRENDR_COMMON_BANDS)
    out = _harmonize_oli_to_etm(img)
    # etm = (oli - intercept) / slope, per band.
    expected_red = (0.30 - ROY_OLI_TO_ETM_INTERCEPTS[2]) / ROY_OLI_TO_ETM_SLOPES[2]
    assert first_value(out, "RED") == pytest.approx(expected_red, rel=1e-6)


@pytest.mark.ee
def test_segmentation_band_is_loss_positive(ee_session, first_value):
    from eetools.landtrendr.collection import _segmentation_band

    # NBR = (NIR - SWIR2)/(NIR + SWIR2) = (0.4 - 0.1)/(0.4 + 0.1) = 0.6
    comp = ee_session.Image.constant([0.4, 0.1]).rename(["NIR", "SWIR2"])
    seg = _segmentation_band(comp, "NBR")
    assert seg.bandNames().getInfo() == ["NBR"]
    # Oriented loss-positive: the natural NBR is negated.
    assert first_value(seg, "NBR") == pytest.approx(-0.6)


@pytest.mark.ee
def test_segmentation_band_msavi2_is_negated(ee_session, first_value):
    import math

    from eetools.landtrendr.collection import _segmentation_band

    # A generalized INDEX_REGISTRY index (dist_dir defaults to -1: greenness falls with loss).
    comp = ee_session.Image.constant([0.5, 0.3]).rename(["NIR", "RED"])
    seg = _segmentation_band(comp, "MSAVI2")
    assert seg.bandNames().getInfo() == ["MSAVI2"]
    natural = (2 * 0.5 + 1 - math.sqrt((2 * 0.5 + 1) ** 2 - 8 * (0.5 - 0.3))) / 2
    assert first_value(seg, "MSAVI2") == pytest.approx(-natural)


@pytest.mark.ee
def test_segmentation_band_bsi_used_as_is(ee_session, first_value):
    from eetools.landtrendr.collection import _segmentation_band

    # BSI rises with degradation (LANDTRENDR_DIST_DIR = +1), so it is NOT negated.
    comp = ee_session.Image.constant([0.1, 0.3, 0.5, 0.25]).rename(
        ["BLUE", "RED", "NIR", "SWIR1"]
    )
    seg = _segmentation_band(comp, "BSI")
    assert seg.bandNames().getInfo() == ["BSI"]
    num = (0.25 + 0.30) - (0.50 + 0.10)
    den = (0.25 + 0.30) + (0.50 + 0.10)
    assert first_value(seg, "BSI") == pytest.approx(num / den)


@pytest.mark.ee
def test_get_fitted_stack_index_none_is_dense(ee_session, first_value):
    from eetools.constants import LANDTRENDR_SEGMENTATION_SELF_BAND
    from eetools.landtrendr.outputs import get_fitted_stack

    # Regression test for the ragged-array bug: get_fitted_stack(index=None) must read the
    # internal LANDTRENDR_SEGMENTATION_SELF_BAND FTV band, which (like every FTV band) is
    # guaranteed dense (exactly one value per requested year) regardless of input masking —
    # unlike the raw "LandTrendr" band's fitted-value row, which is only as long as a given
    # pixel's count of valid (unmasked) input observations. Hand-build a fake LandTrendr
    # output with just that one FTV band (one value per year, via .toArray()) to exercise
    # the dense path without needing a real masked scenario.
    values = [0.10, 0.20, 0.30]
    fake_lt = (
        ee_session.Image.constant(values)
        .rename(["y2010", "y2011", "y2012"])
        .toArray()
        .rename(f"{LANDTRENDR_SEGMENTATION_SELF_BAND}_fit")
    )

    stack = get_fitted_stack(fake_lt, 2010, 2012, index=None)
    assert stack.bandNames().getInfo() == ["yr_2010", "yr_2011", "yr_2012"]
    assert first_value(stack, "yr_2011") == pytest.approx(0.20)


# --------------------------------------------------------------------------- #
# End-to-end against the real Landsat archive
# --------------------------------------------------------------------------- #
@pytest.mark.ee
@pytest.mark.slow
def test_build_landtrendr_collection_real(ee_session, small_aoi):
    from eetools.landtrendr.collection import build_landtrendr_collection

    col = build_landtrendr_collection(small_aoi, 2008, 2017, segmentation_index="NBR")
    assert isinstance(col, ee_session.ImageCollection)
    assert col.size().getInfo() == 10  # one image per year, inclusive
    # Band 2 is always the internal natural-signed self-duplicate FTV band (see
    # LANDTRENDR_SEGMENTATION_SELF_BAND) that makes get_fitted_stack(index=None) dense.
    assert col.first().bandNames().getInfo() == ["NBR", "segmentation_self"]


@pytest.mark.ee
@pytest.mark.slow
def test_run_landtrendr_outputs_segmentation_and_rmse(ee_session, small_aoi):
    from eetools.landtrendr.segmentation import run_landtrendr_from_aoi

    lt = run_landtrendr_from_aoi(small_aoi, 2008, 2017, segmentation_index="NBR")
    names = lt.bandNames().getInfo()
    assert "LandTrendr" in names
    assert "rmse" in names


@pytest.mark.ee
@pytest.mark.slow
def test_get_change_map_and_fitted_stack(ee_session, small_aoi):
    from eetools.landtrendr.outputs import (
        get_change_map,
        get_fitted_stack,
        get_segment_data,
    )
    from eetools.landtrendr.segmentation import run_landtrendr_from_aoi

    lt = run_landtrendr_from_aoi(small_aoi, 2008, 2017, segmentation_index="NBR")

    change = get_change_map(lt)
    change_names = change.bandNames().getInfo()
    for band in ("yod", "mag", "dur"):
        assert band in change_names

    stack = get_fitted_stack(lt, 2008, 2017)
    assert len(stack.bandNames().getInfo()) == 10  # one band per year

    seg = get_segment_data(lt)
    assert isinstance(seg, ee_session.Image)
    assert len(seg.bandNames().getInfo()) == 1  # single array band
