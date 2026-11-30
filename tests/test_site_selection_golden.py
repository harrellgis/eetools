"""Offline golden tests for site-selection workflows."""

import json
from importlib import import_module
from typing import Any

import pandas as pd
import pytest
from shapely.geometry import Polygon, box

# Package paths: the only lines to change when this test moves with site_selection.
CONSTANTS = "eetools.constants"
SS = "eetools.site_selection"
constants = import_module(CONSTANTS)
domain = import_module(f"{SS}.domain")
predictors = import_module(f"{SS}.predictors")
ss_types = import_module(f"{SS}.types")
workflows = import_module(f"{SS}.workflows")

END_YEAR = 2024
SCREEN_CELL_M = 2000.0
TIERS_KM = (4.0, 8.0, 12.0)
ASSET_IDS = {"vecea": "x", "soilgrids_wrb": "y"}
VECEA_CLASS = 35
WRB_GROUP = 3
ELEVATION = 1450.0
RAINFALL = 850.0
ENV_CENTERS = {
    "elevation": ELEVATION,
    "bio12": RAINFALL,
    "bio01": 23.0,
    "sand": 45.0,
    "clay": 25.0,
    "hand": 15.0,
    "slope": 5.0,
    "cwd": 300.0,
    "aridity": 0.65,
    "bio04": 120.0,
    "bio15": 55.0,
    "tpi": 2.0,
}


# --------------------------------------------------------------------------- #
# Synthetic reductions                                                        #
# --------------------------------------------------------------------------- #
class _ScreeningTables(ss_types.ScreeningTables):
    def check_key(self, _key: dict[str, Any]) -> None:
        return None


class _GeometryStub:
    def buffer(self, *_args: object, **_kwargs: object) -> "_GeometryStub":
        return self


def _focal_geometry() -> Polygon:
    return box(36.8, -1.1, 36.821, -1.079)


def _grid(focal_site: Polygon) -> tuple[pd.DataFrame, str]:
    focal_ll = domain.load_focal_geometry(focal_site)
    crs = domain.utm_projection_for(focal_ll)
    focal_utm = domain.to_utm(focal_ll, crs)
    screen, fine = domain.derive_cell_size(
        domain.geodesic_area_m2(focal_ll), SCREEN_CELL_M
    )
    assert screen == fine
    grid = domain.build_candidate_grid(focal_utm, TIERS_KM[-1] * 1000, screen, TIERS_KM)
    excluded = focal_utm.buffer(constants.DEFAULT_EXCLUDE_BUFFER_M)
    return domain.apply_exclusions(grid.loc[grid["tier"] > 0], excluded, crs), crs


def _focal_profile() -> predictors.FocalProfile:
    samples = pd.DataFrame(
        {
            name: [
                ENV_CENTERS[name] * factor
                for factor in (0.8 + step * 0.004 for step in range(101))
            ]
            for name in constants.ENV_PREDICTORS
        }
    )
    return predictors.FocalProfile(
        native_counts={"vecea_class": 10, "wrb_group": 10},
        shares={"vecea_class": {VECEA_CLASS: 1.0}, "wrb_group": {WRB_GROUP: 1.0}},
        buffered={},
        elevation={"median": ELEVATION, "p5": ELEVATION - 20, "p95": ELEVATION + 20},
        rainfall={"mean": RAINFALL, "p5": RAINFALL - 30, "p95": RAINFALL + 30},
        coast_dist=None,
        mess_reference=samples.melt(var_name="predictor", value_name="value"),
        span_samples=samples.iloc[::25],
    )


def _band_values(grid: pd.DataFrame, *, degraded: bool) -> dict[str, float | pd.Series]:
    cell = 31 * grid["ix"] + grid["iy"]
    quality = (cell % 997) / 997
    # Give NDMI a different ordering so swapping deficit weights changes scores.
    moisture = ((7 * cell) % 997) / 997
    natural = 0.92 + 0.06 * ((17 * cell) % 997) / 997
    persistence = natural.where(grid["ix"] % 3 != 0, 0.75)
    env = {
        name: ENV_CENTERS[name] * (0.86 + 0.28 * ((2 * i + 3) * cell % 997) / 997)
        for i, name in enumerate(constants.ENV_PREDICTORS)
    }
    values = {
        **env,
        "rain_mean_annual": env["bio12"],
        "ndvi_state": 0.5 + 0.1 * quality,
        "ndmi_state": 0.25 + 0.1 * moisture,
        "ndvi_trend": -0.002 * quality,
        "nbr_trend": -0.002 * (1 - quality),
        "natural_frac": natural,
        "core_frac": 0.7 + 0.2 * quality,
        "ghm": 0.25 - 0.2 * quality,
        "loss_since_2000_frac": 0.005 + 0.01 * quality + 0.008 * (grid["iy"] % 8 == 4),
        "dwc_valid_share": 1.0,
        "dwc_nat_share_all": natural,
        "dwc_nat_share_all_but_one": natural,
        "dw_valid_share": 1.0,
        "dw_nat_share_all": persistence,
        "dw_nat_share_all_but_one": persistence,
        "wc_dw_nat_share_all": persistence - 0.01,
        "wc_dw_nat_share_all_but_one": persistence - 0.01,
    }
    if degraded:
        conversion_year = 2020 + 2 * (grid["iy"] % 4 == 0)
        converted = 0.6 + 0.2 * quality
        values.update(
            {
                "ndvi_base": 0.58 + 0.08 * (grid["ix"] % 5 == 0),
                "ndmi_base": 0.32 + 0.07 * moisture,
                "dw_nat_share_all": 1 - converted,
                "dw_nat_share_all_but_one": 1 - converted,
                "wc_dw_nat_share_all": 0.99 - converted,
                "wc_dw_nat_share_all_but_one": 0.99 - converted,
                "dw_crop_share": converted,
                "dw_built_share": 0.0,
                "dw_conversion_year": conversion_year,
                **{
                    f"dw_converted_by_{year}": converted.where(
                        conversion_year <= year, 0.0
                    )
                    for year in range(2020, END_YEAR + 1)
                },
            }
        )
    return values


def _screening_tables(
    focal_site: Polygon, *, degraded: bool = False
) -> _ScreeningTables:
    grid, crs = _grid(focal_site)
    geometry = _GeometryStub()
    ctx = predictors.RunContext(
        focal_ee=geometry,
        exclusion_ee=geometry,
        search_ee=geometry,
        crs=crs,
        end_year=END_YEAR,
        trend_start_year=END_YEAR - constants.TREND_WINDOW_YEARS + 1,
        state_start_year=END_YEAR - constants.STATE_WINDOW_YEARS + 1,
        asset_ids=ASSET_IDS,
    )
    families = predictors.families(ctx)
    values = _band_values(grid, degraded=degraded)
    columns = {}
    for name in (
        "stage1",
        "climate",
        "env",
        "ndvi",
        "nbar",
        "fraction",
        *(("ndvi_base", "nbar_base") if degraded else ("dw_coarse",)),
        "dw_landuse",
    ):
        family = families[name]
        default = 1.0 if name == "stage1" else 0.0
        for band in family.bands:
            for column in predictors.output_columns([band], family.stats):
                columns[column] = values.get(band, default)
        columns[f"_done_{name}"] = True
    labels = {
        band: json.dumps({code: 10})
        for band, code in zip(
            families["labels"].bands, (VECEA_CLASS, WRB_GROUP), strict=True
        )
    }
    return _ScreeningTables(
        coarse=pd.DataFrame(columns, index=grid.index),
        fine=pd.DataFrame(),
        labels=pd.DataFrame({**labels, "_done_labels": True}, index=grid.index),
        embeddings=pd.DataFrame(),
        key={},
    )


def _gate_counts(pool: pd.DataFrame) -> dict[str, int]:
    reasons = pool["gate_reason"]
    return {"eligible": int(reasons.isna().sum()), **reasons.value_counts().to_dict()}


@pytest.fixture
def _stub_earth_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(workflows, "check_required_assets", lambda _: ASSET_IDS.copy())
    monkeypatch.setattr(predictors, "shapely_to_ee", lambda _: _GeometryStub())
    monkeypatch.setattr(
        predictors, "profile_focal", lambda *_args, **_kwargs: _focal_profile()
    )


# --------------------------------------------------------------------------- #
# Reference workflow                                                          #
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("span_mode", "expected_order"),
    [("rank", [0, 1, 2, 3, 4]), ("spanning", [0, 2, 1])],
)
def test_reference_golden(
    _stub_earth_engine: None, span_mode: str, expected_order: list[int]
) -> None:
    """Pin the reference shortlist and final pool gates."""
    focal_site = _focal_geometry()
    result = workflows.identify_reference_sites(
        focal_site,
        screening=_screening_tables(focal_site),
        end_year=END_YEAR,
        screen_cell_m=SCREEN_CELL_M,
        tier_distances_km=TIERS_KM,
        n_candidates=5,
        use_embeddings=False,
        span_environment=span_mode == "spanning",
    )
    ranked = result.ranked
    expected = (
        pd.DataFrame(
            [
                ("2500_103_3954", 0.69140625, 0.7375, 0.875, True),
                ("2500_103_3952", 0.675, 0.675, 1.0, True),
                ("2500_103_3950", 0.4921875, 0.5625, 0.75, True),
                ("2500_103_3948", 0.2919921875, 0.40625, 0.4375, False),
                ("2500_101_3954", 0.284375, 0.56875, 0.0, True),
            ],
            columns=["cell_id", "rank_score", "intactness", "env_sim", "mandatory_met"],
        )
        .set_index("cell_id")
        .iloc[expected_order]
    )
    assert result.params["rung_reached"] == "T1-2 strict"
    assert result.params["span_mode"] == span_mode
    assert ranked.index.tolist() == expected.index.tolist()
    assert ranked["rank"].tolist() == list(range(1, len(expected) + 1))
    for column in ("rank_score", "intactness", "env_sim"):
        assert ranked[column].tolist() == pytest.approx(
            expected[column].tolist(), rel=1e-9
        )
    assert ranked["mandatory_met"].tolist() == expected["mandatory_met"].tolist()
    assert len(result.pool) == 17
    assert _gate_counts(result.pool) == {"eligible": 9, "natural_persist": 8}


# --------------------------------------------------------------------------- #
# Degraded workflow                                                           #
# --------------------------------------------------------------------------- #
def test_degraded_golden(
    _stub_earth_engine: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pin the generic degraded shortlist and final pool gates."""
    monkeypatch.setattr(
        predictors,
        "reduce_focal_anchor_state",
        lambda _ctx: {
            "ndvi_base": 0.62,
            "ndvi_state": 0.59,
            "ndmi_base": 0.38,
            "ndmi_state": 0.34,
        },
    )
    monkeypatch.setattr(
        predictors,
        "reduce_dw_context",
        lambda _ctx, cells: pd.DataFrame(
            {"dw_bare": 0.1, "dw_crops": 0.6, "dw_built": 0.0},
            index=[*cells.index, "__focal__"],
        ),
    )
    focal_site = _focal_geometry()
    result = workflows.identify_degraded_sites(
        focal_site,
        screening=_screening_tables(focal_site, degraded=True),
        degradation_type="generic",
        signature_mode="rules",
        project_start_year=2021,
        end_year=END_YEAR,
        screen_cell_m=SCREEN_CELL_M,
        tier_distances_km=TIERS_KM,
        n_candidates=5,
    )
    ranked = result.ranked
    assert result.params["rung_reached"] == "T1-2 strict"
    assert ranked.index.tolist() == [
        "2500_103_3953",
        "2500_103_3951",
        "2500_103_3949",
        "2500_99_3953",
        "2500_99_3951",
    ]
    assert ranked["rank"].tolist() == [1, 2, 3, 4, 5]
    assert ranked["degradation"].tolist() == pytest.approx(
        [
            0.5568181818181818,
            0.5795454545454545,
            0.6022727272727272,
            0.48863636363636365,
            0.5113636363636364,
        ],
        rel=1e-9,
    )
    assert ranked["degradation_pct"].tolist() == pytest.approx(
        [
            0.7777777777777778,
            0.8888888888888888,
            1.0,
            0.4444444444444444,
            0.5555555555555556,
        ],
        rel=1e-9,
    )
    assert ranked["rank_score"].tolist() == pytest.approx(
        [
            0.5568181818181818,
            0.5473484848484848,
            0.5353535353535352,
            0.40719696969696967,
            0.3693181818181818,
        ],
        rel=1e-9,
    )
    for column in ("below_baseline", "below_baseline_ndvi", "below_baseline_ndmi"):
        assert ranked[column].tolist() == [True] * 5
    assert ranked["pathway_gate"].tolist() == ["pass"] * 5
    assert ranked["pathway_test"].tolist() == ["landuse"] * 5
    assert ranked["pathway_example"].tolist() == [False] * 5
    assert ranked["anchor_check"].tolist() == ["review"] * 5
    assert ranked["dw_crops_focal"].tolist() == pytest.approx([0.6] * 5, rel=1e-9)
    assert len(result.pool) == 21
    assert _gate_counts(result.pool) == {
        "eligible": 10,
        "below_baseline": 9,
        "pathway": 2,
    }
