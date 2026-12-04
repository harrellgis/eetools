"""Test local spectral unmixing, QA and endmember selection."""

import subprocess
import sys
from typing import NamedTuple

import numpy as np
import pytest

from eetools import sma
from eetools.constants import L8_BAND_MAP, L8_BANDS

BANDS = ["B2", "B3", "B4", "B8", "B11", "B12"]

SPECTRA = {
    "GV": np.array([0.03, 0.06, 0.03, 0.40, 0.18, 0.08]),
    "NPV": np.array([0.08, 0.11, 0.15, 0.25, 0.38, 0.24]),
    "Soil": np.array([0.10, 0.14, 0.20, 0.26, 0.33, 0.30]),
    "Shade": np.zeros(6),
}
TRUE_EM = np.array([SPECTRA[c] for c in sma.CLASSES], dtype="float64").T


def test_fcls_recovers_known_fractions() -> None:
    rng = np.random.default_rng(1)
    frac = rng.dirichlet([1, 1, 1, 1], size=500)
    px = frac @ TRUE_EM.T
    got, rms = sma.fcls(px, TRUE_EM)
    assert np.allclose(got, frac, atol=1e-4)
    assert np.all(got >= 0) and np.allclose(got.sum(axis=1), 1, atol=1e-4)
    assert rms.max() < 1e-5


def test_fcls_constraints_hold_outside_the_simplex() -> None:
    px = np.array([1.5 * SPECTRA["GV"], SPECTRA["GV"] - 0.02])
    got, _ = sma.fcls(np.clip(px, 0, None), TRUE_EM)
    assert np.all(got >= 0) and np.allclose(got.sum(axis=1), 1, atol=1e-3)


def test_ndfi_and_gv_shade() -> None:
    px = np.stack([
        SPECTRA["GV"],  # pure GV: NDFI 1
        0.5 * SPECTRA["GV"] + 0.5 * SPECTRA["Soil"],  # NDFI 0
        0.6 * SPECTRA["GV"] + 0.4 * SPECTRA["Shade"],  # GV_shade 1, NDFI 1
        SPECTRA["Shade"],  # all shade: undefined
    ])  # fmt: skip
    out = sma.unmix_pixels(px, TRUE_EM)
    assert out["NDFI"][0] == pytest.approx(1, abs=1e-4)
    assert out["NDFI"][1] == pytest.approx(0, abs=1e-4)
    assert out["GV_shade"][2] == pytest.approx(1, abs=1e-3)
    assert out["NDFI"][2] == pytest.approx(1, abs=1e-3)
    assert np.isnan(out["NDFI"][3]) and np.isnan(out["GV_shade"][3])
    f = np.array([0.4, 0.3, 0.1, 0.2])
    o = sma.unmix_pixels((TRUE_EM @ f)[None, :], TRUE_EM)
    gvs = 0.4 / 0.8
    assert o["NDFI"][0] == pytest.approx((gvs - 0.4) / (gvs + 0.4), abs=1e-4)


def test_sto_fractions_can_leave_range() -> None:
    rng = np.random.default_rng(4)
    frac = rng.dirichlet([1, 1, 1, 1], size=50)
    assert np.allclose(sma.sto_fractions(frac @ TRUE_EM.T, TRUE_EM), frac, atol=1e-6)
    bright = (1.5 * SPECTRA["GV"])[None, :]  # brighter than any endmember
    sto = sma.sto_fractions(bright, TRUE_EM)[0]
    assert sto[0] > 1 and sto[3] < 0 and sto.sum() == pytest.approx(1, abs=1e-4)


def test_qa_pass_inside_simplex() -> None:
    rng = np.random.default_rng(2)
    px = rng.dirichlet([1, 1, 1, 1], size=200) @ TRUE_EM.T
    q = sma.qa_row(px, TRUE_EM, sma.unmix_pixels(px, TRUE_EM))
    assert q["qa_pass"] and q["in_range_min"] == 1.0 and q["rms_mean"] < 1e-5
    assert set(q) >= {
        "rms_mean",
        "rms_median",
        "rms_p95",
        "in_range_GV",
        "in_range_Shade",
    }


def test_qa_range_fails_outside_simplex_although_fcls_is_in_range() -> None:
    rng = np.random.default_rng(5)
    inside = rng.dirichlet([1, 1, 1, 1], size=95) @ TRUE_EM.T
    outside = np.tile(1.5 * SPECTRA["GV"], (5, 1))  # 5% of pixels off the simplex
    px = np.vstack([inside, outside])
    out = sma.unmix_pixels(px, TRUE_EM)
    fcls = np.stack([out[c] for c in sma.CLASSES], axis=1)
    assert (fcls >= 0).all() and (fcls <= 1 + 1e-6).all()  # constrained: in range
    q = sma.qa_row(px, TRUE_EM, out)
    assert q["in_range_GV"] == pytest.approx(0.95) and not q["qa_pass"]
    loose = sma.qa_row(px, TRUE_EM, out, in_range_min=0.9, rms_max=1)
    assert loose["qa_pass"]


def test_qa_rms_stat_and_threshold() -> None:
    rng = np.random.default_rng(6)
    px = rng.dirichlet([1, 1, 1, 1], size=200) @ TRUE_EM.T
    px[:20] += 0.3  # 10% of pixels badly modelled: high RMS
    out = sma.unmix_pixels(px, TRUE_EM)
    q = sma.qa_row(px, TRUE_EM, out, rms_stat="median", in_range_min=0)
    assert q["qa_pass"]  # median ignores the 10%
    assert not sma.qa_row(px, TRUE_EM, out, rms_stat="p95", in_range_min=0)["qa_pass"]
    empty = np.empty((0, 6))
    assert (
        sma.qa_row(empty, TRUE_EM, sma.unmix_pixels(empty, TRUE_EM))["qa_pass"] is False
    )


def test_sensitivity_baseline_matches_qa_row() -> None:
    pixels = np.stack([SPECTRA["GV"], SPECTRA["Shade"], 1.5 * SPECTRA["GV"]])
    out = sma.unmix_pixels(pixels, TRUE_EM)
    kwargs = {"rms_max": 1.0, "rms_stat": "median", "in_range_min": 0.5}
    expected = {"set": "true", **sma.qa_row(pixels, TRUE_EM, out, **kwargs)}
    for metric in sma.OUTPUT_METRICS[:-1]:
        expected[f"mean_{metric}"] = pytest.approx(np.nanmean(out[metric]))
        expected[f"mad_{metric}"] = 0.0
    assert sma.endmember_sensitivity(pixels, {"true": TRUE_EM}, **kwargs) == [expected]


def test_sensitivity_perturbed_set() -> None:
    pixels = np.stack([0.5 * SPECTRA["GV"] + 0.5 * SPECTRA["Soil"], SPECTRA["GV"]])
    dark_soil = TRUE_EM.copy()
    dark_soil[:, sma.CLASSES.index("Soil")] *= 0.8
    sets = {"true": TRUE_EM, "dark_soil": dark_soil}
    true_row, dark_row = sma.endmember_sensitivity(pixels, sets)
    assert [true_row["set"], dark_row["set"]] == list(sets)
    soil = sma.unmix_pixels(pixels, TRUE_EM)["Soil"]
    dark = sma.unmix_pixels(pixels, dark_soil)["Soil"]
    assert dark_row["mad_Soil"] > 0
    assert dark_row["mad_Soil"] == pytest.approx(np.mean(np.abs(dark - soil)))
    true_row, dark_row = sma.endmember_sensitivity(pixels, sets, baseline="dark_soil")
    assert [true_row["set"], dark_row["set"]] == list(sets)
    assert true_row["mad_Soil"] == pytest.approx(np.mean(np.abs(dark - soil)))
    assert all(dark_row[f"mad_{metric}"] == 0 for metric in sma.OUTPUT_METRICS[:-1])


def test_sensitivity_raises() -> None:
    pixels = SPECTRA["GV"][None, :]
    with pytest.raises(ValueError, match="sets"):
        sma.endmember_sensitivity(pixels, {})
    with pytest.raises(ValueError, match="baseline"):
        sma.endmember_sensitivity(pixels, {"true": TRUE_EM}, baseline="missing")


@pytest.mark.filterwarnings("error")
def test_sensitivity_empty_pixels() -> None:
    (row,) = sma.endmember_sensitivity(np.empty((0, len(BANDS))), {"true": TRUE_EM})
    assert row["n_px"] == 0 and row["qa_pass"] is False
    for metric in sma.OUTPUT_METRICS[:-1]:
        assert np.isnan(row[f"mean_{metric}"])
        assert np.isnan(row[f"mad_{metric}"])


def test_out_of_range_rows() -> None:
    rng = np.random.default_rng(5)
    inside = rng.dirichlet([1, 1, 1, 1], size=95) @ TRUE_EM.T
    outside = np.tile(1.5 * SPECTRA["GV"], (5, 1))
    fractions, _ = sma.fcls(outside, TRUE_EM)
    expected_residuals = (outside - fractions @ TRUE_EM.T).mean(axis=0)
    rows = sma.out_of_range(np.vstack([inside, outside]), TRUE_EM, BANDS)
    assert [(row["class"], row["side"]) for row in rows] == [
        (name, side) for name in sma.CLASSES for side in ("low", "high")
    ]
    for row in rows:
        if (row["class"], row["side"]) in {("GV", "high"), ("Shade", "low")}:
            assert row["n_px"] == 5
            assert row["share"] == pytest.approx(0.05)
            assert row["resid_B8"] > 0
            residuals = [row[f"resid_{band}"] for band in BANDS]
            assert residuals == pytest.approx(expected_residuals)
        else:
            assert row["n_px"] == 0
            assert row["share"] == 0
            assert all(np.isnan(row[f"resid_{band}"]) for band in BANDS)
    assert all(row["share"] == 0 for row in sma.out_of_range(inside, TRUE_EM, BANDS))


def test_out_of_range_matches_qa_row() -> None:
    pixels = np.stack([SPECTRA["Shade"], SPECTRA["Soil"], 1.5 * SPECTRA["GV"]])
    qa = sma.qa_row(pixels, TRUE_EM, sma.unmix_pixels(pixels, TRUE_EM))
    rows = sma.out_of_range(pixels, TRUE_EM, BANDS)
    for index, name in enumerate(sma.CLASSES):
        low, high = rows[2 * index : 2 * index + 2]
        assert 1 - low["share"] - high["share"] == pytest.approx(qa[f"in_range_{name}"])


def test_out_of_range_raises() -> None:
    with pytest.raises(ValueError, match="bands"):
        sma.out_of_range(SPECTRA["GV"][None, :], TRUE_EM, BANDS[:-1])
    with pytest.raises(ValueError, match="unique"):
        sma.out_of_range(SPECTRA["GV"][None, :], TRUE_EM, BANDS[:-1] + BANDS[:1])


@pytest.mark.filterwarnings("error")
def test_out_of_range_empty_pixels() -> None:
    rows = sma.out_of_range(np.empty((0, len(BANDS))), TRUE_EM, BANDS)
    assert len(rows) == 8
    for row in rows:
        assert row["n_px"] == 0
        assert np.isnan(row["share"])
        assert all(np.isnan(row[f"resid_{band}"]) for band in BANDS)


def test_fcls_rejects_nonfinite_endmembers() -> None:
    endmembers = TRUE_EM.copy()
    endmembers[0, 0] = np.nan
    with pytest.raises(ValueError, match="endmember matrix has non-finite values"):
        sma.fcls(SPECTRA["GV"][None, :], endmembers)


def test_import_sma_does_not_load_scipy() -> None:
    subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys\nimport eetools.sma\nassert 'scipy' not in sys.modules\n",
        ],
        check=True,
        capture_output=True,
        text=True,
    )


# --------------------------------------------------------------------------- #
# Endmember selection                                                         #
# --------------------------------------------------------------------------- #


class _Sample(NamedTuple):
    refl: np.ndarray
    woody_gv: np.ndarray
    woody_nonwoody: np.ndarray
    chm_valid: np.ndarray


def sample(
    rng: np.random.Generator, n_each: int = 400, noise: float = 0.003
) -> _Sample:
    """n_each pure GV, NPV and Soil pixels plus n_each 50/50 GV-NPV mixes."""
    rows, wg, wn = [], [], []
    for cls, w5, w2 in (("GV", 1.0, 1.0), ("NPV", 0.0, 0.0), ("Soil", 0.0, 0.0)):
        rows.append(SPECTRA[cls] + rng.normal(0, noise, (n_each, 6)))
        wg += [w5] * n_each
        wn += [w2] * n_each
    rows.append(
        0.5 * SPECTRA["GV"] + 0.5 * SPECTRA["NPV"] + rng.normal(0, noise, (n_each, 6))
    )
    wg += [0.5] * n_each
    wn += [1.0] * n_each
    refl = np.clip(np.concatenate(rows), 0.001, 1)
    return _Sample(refl, np.array(wg), np.array(wn), np.ones(len(refl)))


@pytest.fixture
def rng() -> np.random.Generator:
    return np.random.default_rng(0)


def test_candidates_follow_rules(rng: np.random.Generator) -> None:
    s = sample(rng)
    m = sma.candidates(s.refl, BANDS, s.woody_gv, s.woody_nonwoody, s.chm_valid)
    n = 400
    gv, npv, soil = m["GV"], m["NPV"], m["Soil"]
    assert gv[:n].sum() == pytest.approx(0.05 * n, abs=2) and not gv[n:].any()
    assert npv[n : 2 * n].any() and not npv[:n].any() and not npv[3 * n :].any()
    assert soil[2 * n : 3 * n].any() and not soil[: 2 * n].any()
    # NPV comes from the high-NDTI end of the open pool, Soil from the low end.
    assert not (npv & soil).any()


def test_chm_valid_gate(rng: np.random.Generator) -> None:
    s = sample(rng)
    s.chm_valid[:] = 0.5
    m = sma.candidates(s.refl, BANDS, s.woody_gv, s.woody_nonwoody, s.chm_valid)
    assert not any(v.any() for v in m.values())


def test_candidates_match_renamed_bands(rng: np.random.Generator) -> None:
    s = sample(rng)
    expected = sma.candidates(s.refl, BANDS, s.woody_gv, s.woody_nonwoody, s.chm_valid)
    actual = sma.candidates(
        s.refl,
        L8_BANDS,
        s.woody_gv,
        s.woody_nonwoody,
        s.chm_valid,
        band_map=L8_BAND_MAP,
    )
    assert actual.keys() == expected.keys()
    for cls in expected:
        np.testing.assert_array_equal(actual[cls], expected[cls])


def _mixed_pools(
    rng: np.random.Generator, n: int = 2000, noise: float = 0.002
) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
    """Build pools with 5% near-pure pixels and 95% mixtures with shade."""
    truth = {c: np.asarray(SPECTRA[c], dtype="float64") for c in ("GV", "NPV", "Soil")}
    pools = {}
    for c in truth:
        others = [o for o in truth if o != c]
        pure = rng.uniform(0.95, 1.0, n // 20)
        main = np.concatenate([pure, rng.uniform(0.4, 0.95, n - len(pure))])
        rest = 1 - main
        w = rng.dirichlet([1, 1, 1], len(main)) * rest[:, None]  # other two + shade
        x = (
            main[:, None] * truth[c]
            + w[:, :1] * truth[others[0]]
            + w[:, 1:2] * truth[others[1]]
        )
        pools[c] = x + rng.normal(0, noise, x.shape)
    return truth, pools


def test_vertex_recovers_extremes_median_does_not(rng: np.random.Generator) -> None:
    truth, pools = _mixed_pools(rng)
    med, it0, _ = sma.vertex_spectra(pools, {}, 1.0, 10)
    vert, iters, converged = sma.vertex_spectra(pools, {}, 0.01, 10)
    assert it0 == 0 and converged and 1 <= iters < sma.VERTEX_MAX_ITER
    for c in truth:
        err_med = np.abs(med[c] - truth[c]).max()
        err_vert = np.abs(vert[c] - truth[c]).max()
        assert err_vert < 0.01 < err_med  # median biased toward the interior

    # The vertex simplex holds the pools: the sum-to-one fractions stay in range.
    def in_range(spec: dict[str, np.ndarray]) -> float:
        e = np.column_stack([spec["GV"], spec["NPV"], spec["Soil"], np.zeros(6)])
        f = sma.sto_fractions(np.concatenate(list(pools.values())), e)
        return float(np.mean(((f >= -0.005) & (f <= 1.005)).all(axis=1)))

    # (noise on the near-pure pixels leaves a few just outside the true simplex)
    assert in_range(vert) > 0.9 and in_range(vert) > in_range(med) + 0.2


def test_vertex_keeps_fixed_classes(rng: np.random.Generator) -> None:
    truth, pools = _mixed_pools(rng)
    fixed = {"Soil": truth["Soil"]}
    vert, _, _ = sma.vertex_spectra(
        {c: pools[c] for c in ("GV", "NPV")}, fixed, 0.01, 10
    )
    assert set(vert) == {"GV", "NPV"}
    for c in vert:
        assert np.abs(vert[c] - truth[c]).max() < 0.01
