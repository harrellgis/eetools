"""Test local spectral unmixing and QA."""

import subprocess
import sys

import numpy as np
import pytest

from eetools import sma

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
