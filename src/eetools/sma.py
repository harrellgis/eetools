"""Perform local spectral mixture analysis on reflectance arrays."""

from typing import Any, Literal

import numpy as np

CLASSES = ("GV", "NPV", "Soil", "Shade")
SUM_TO_ONE_WEIGHT = 100.0
_SHADE_EPS = 1e-6
_RANGE_TOL = 1e-3
OUTPUT_METRICS = ("GV", "NPV", "Soil", "Shade", "GV_shade", "NDFI", "RMS")


# --------------------------------------------------------------------------- #
# Unmixing                                                                    #
# --------------------------------------------------------------------------- #


def fcls(
    pixels: np.ndarray, endmembers: np.ndarray, weight: float = SUM_TO_ONE_WEIGHT
) -> tuple[np.ndarray, np.ndarray]:
    """Fit nonnegative fractions with a weighted sum-to-one constraint.

    Args:
        pixels: Pixel-by-band reflectance observations.
        endmembers: Band-by-class reflectance matrix in the same band order.
        weight: Weight of the sum-to-one row, default 100.

    Returns:
        Fractions in (pixels, classes) and per-pixel RMS in reflectance units.

    Raises:
        ValueError: The endmember matrix contains nonfinite values.
    """
    from scipy.optimize import nnls

    if not np.all(np.isfinite(endmembers)):
        raise ValueError("endmember matrix has non-finite values")
    n, nb = pixels.shape
    k = endmembers.shape[1]
    a = np.vstack([endmembers, np.full((1, k), weight)])
    frac = np.empty((n, k))
    rhs = np.empty(nb + 1)
    rhs[nb] = weight
    for i in range(n):
        rhs[:nb] = pixels[i]
        frac[i] = nnls(a, rhs)[0]
    resid = pixels - frac @ endmembers.T
    return frac, np.sqrt(np.mean(resid**2, axis=1))


def unmix_pixels(pixels: np.ndarray, endmembers: np.ndarray) -> dict[str, np.ndarray]:
    """Calculate fractions, shade-normalised GV, NDFI and residual RMS.

    Args:
        pixels: Pixel-by-band reflectance observations in the same band order.
        endmembers: Band-by-class reflectance matrix with columns in CLASSES order.

    Returns:
        Arrays keyed by OUTPUT_METRICS, with NaN where undefined.
    """
    frac, rms = fcls(pixels, endmembers)
    out = {c: frac[:, i] for i, c in enumerate(CLASSES)}
    lit = 1.0 - out["Shade"]
    ok = lit > _SHADE_EPS
    with np.errstate(divide="ignore", invalid="ignore"):
        gv_shade = np.where(ok, out["GV"] / lit, np.nan)
        denom = gv_shade + out["NPV"] + out["Soil"]
        ndfi = np.where(
            ok & (denom > 0), (gv_shade - out["NPV"] - out["Soil"]) / denom, np.nan
        )
    out["GV_shade"] = gv_shade
    out["NDFI"] = ndfi
    out["RMS"] = rms
    return out


def sto_fractions(
    pixels: np.ndarray, endmembers: np.ndarray, weight: float = SUM_TO_ONE_WEIGHT
) -> np.ndarray:
    """Fit sum-to-one fractions for QA, allowing negative values.

    Args:
        pixels: Pixel-by-band reflectance observations.
        endmembers: Band-by-class reflectance matrix in the same band order.
        weight: Weight of the sum-to-one row, default 100.

    Returns:
        Diagnostic fractions in (pixels, classes).
    """
    k = endmembers.shape[1]
    a = np.vstack([endmembers, np.full((1, k), weight)])
    rhs = np.vstack([pixels.T, np.full((1, len(pixels)), weight)])
    return np.linalg.lstsq(a, rhs, rcond=None)[0].T


# --------------------------------------------------------------------------- #
# Quality assurance                                                           #
# --------------------------------------------------------------------------- #


def qa_row(
    pixels: np.ndarray,
    endmembers: np.ndarray,
    out: dict[str, np.ndarray],
    *,
    rms_max: float = 0.05,
    rms_stat: Literal["mean", "median", "p95"] = "mean",
    in_range_min: float = 0.98,
) -> dict[str, Any]:
    """Check delivered RMS and diagnostic abundance ranges for one site-period.

    Args:
        pixels: Valid pixel-by-band reflectance for the scope being tested.
        endmembers: Band-by-class reflectance matrix with columns in CLASSES order.
        out: Delivered unmix arrays with RMS and GV for the same pixels.
        rms_max: Maximum acceptable RMS in reflectance units.
        rms_stat: RMS statistic to compare with rms_max.
        in_range_min: Minimum share of in-range fractions required per class.

    Returns:
        Record with n_px, rms_mean/median/p95, in_range_<class>, gv_mean and qa_pass.
    """
    n = len(pixels)
    row: dict[str, Any] = {"n_px": n}
    if n == 0:
        row.update({f"rms_{s}": np.nan for s in ("mean", "median", "p95")})
        row.update({f"in_range_{c}": np.nan for c in CLASSES})
        row.update({"in_range_min": np.nan, "gv_mean": np.nan, "qa_pass": False})
        return row
    rms = out["RMS"]
    row["rms_mean"] = float(np.mean(rms))
    row["rms_median"] = float(np.median(rms))
    row["rms_p95"] = float(np.quantile(rms, 0.95))
    sto = sto_fractions(pixels, endmembers)
    tol = _RANGE_TOL
    shares = {c: float(np.mean((sto[:, i] >= -tol) & (sto[:, i] <= 1 + tol)))
              for i, c in enumerate(CLASSES)}  # fmt: skip
    row.update({f"in_range_{c}": v for c, v in shares.items()})
    row["in_range_min"] = min(shares.values())
    row["gv_mean"] = float(np.mean(out["GV"]))
    row["qa_pass"] = bool(
        row[f"rms_{rms_stat}"] <= rms_max and row["in_range_min"] >= in_range_min
    )
    return row
