"""Offline golden tests for site-selection workflows."""

import json
from importlib import import_module
from typing import Any

import pandas as pd
import pytest
from shapely.geometry import Polygon, box

SS = "eetools.site_selection"
constants = import_module(f"{SS.rsplit('.', 1)[0]}.constants")
domain = import_module(f"{SS}.domain")
predictors = import_module(f"{SS}.predictors")
types = import_module(f"{SS}.types")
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
class _ScreeningTables(types.ScreeningTables):
    def check_key(self, key: dict[str, Any]) -> None:
        """Accept prefilled synthetic tables with an empty provenance key."""


class _GeometryStub:
    def buffer(self, *_args: object, **_kwargs: object) -> "_GeometryStub":
        """Return the placeholder for the buffered geometry."""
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


def _band_values(grid: pd.DataFrame) -> dict[str, float | pd.Series]:
    cell = 31 * grid["ix"] + grid["iy"]
    quality = (cell % 997) / 997
    natural = 0.92 + 0.06 * ((17 * cell) % 997) / 997
    persistence = natural.where(grid["ix"] % 3 != 0, 0.75)
    env = {
        name: ENV_CENTERS[name] * (0.86 + 0.28 * ((2 * i + 3) * cell % 997) / 997)
        for i, name in enumerate(constants.ENV_PREDICTORS)
    }
    return {
        **env,
        "rain_mean_annual": env["bio12"],
        "ndvi_state": 0.5 + 0.1 * quality,
        "ndmi_state": 0.25 + 0.1 * quality,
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


def _screening_tables(focal_site: Polygon) -> _ScreeningTables:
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
    values = _band_values(grid)
    columns = {}
    for name in (
        "stage1",
        "climate",
        "env",
        "ndvi",
        "nbar",
        "fraction",
        "dw_coarse",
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
    assert result.pool["gate_reason"].value_counts(dropna=False).to_dict() == {
        None: 9,
        "natural_persist": 8,
    }
