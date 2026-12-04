"""Perform local spectral mixture analysis on reflectance arrays."""

from typing import Any, Literal

import numpy as np

from eetools.constants import S2_BAND_MAP

CLASSES = ("GV", "NPV", "Soil", "Shade")
SUM_TO_ONE_WEIGHT = 100.0
VERTEX_MAX_ITER = 50
VERTEX_TOL = 1e-6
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


def _nanmean(values: np.ndarray) -> float:
    """Average defined values, returning NaN if none are defined."""
    return float(np.nanmean(values)) if (~np.isnan(values)).any() else float("nan")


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


def endmember_sensitivity(
    pixels: np.ndarray,
    sets: dict[str, np.ndarray],
    *,
    baseline: str | None = None,
    rms_max: float = 0.05,
    rms_stat: Literal["mean", "median", "p95"] = "mean",
    in_range_min: float = 0.98,
) -> list[dict[str, Any]]:
    """Compare unmixing outputs across endmember sets.

    Args:
        pixels: Pixel-by-band reflectance in the same band order as the matrices.
        sets: Named band-by-class matrices with columns in CLASSES order.
        baseline: Reference set name, defaulting to the first key in sets.
        rms_max: Maximum acceptable RMS in reflectance units.
        rms_stat: RMS statistic to compare with rms_max.
        in_range_min: Minimum share of in-range fractions required per class.

    Returns:
        Rows in set order: set, qa_row fields, mean_<metric> and mad_<metric> vs baseline.
    """
    if not sets:
        raise ValueError("sets must contain at least one endmember matrix")
    if baseline is None:
        baseline = next(iter(sets))
    if baseline not in sets:
        raise ValueError(f"unknown baseline: {baseline!r}")
    reference = unmix_pixels(pixels, sets[baseline])
    rows = []
    for name, endmembers in sets.items():
        out = reference if name == baseline else unmix_pixels(pixels, endmembers)
        qa = qa_row(
            pixels,
            endmembers,
            out,
            rms_max=rms_max,
            rms_stat=rms_stat,
            in_range_min=in_range_min,
        )
        row = {"set": name, **qa}
        for metric in OUTPUT_METRICS:
            if metric == "RMS":
                continue
            values = out[metric]
            row[f"mean_{metric}"] = _nanmean(values)
            if name == baseline and len(pixels):
                row[f"mad_{metric}"] = 0.0
            else:
                row[f"mad_{metric}"] = _nanmean(np.abs(values - reference[metric]))
        rows.append(row)
    return rows


def out_of_range(
    pixels: np.ndarray, endmembers: np.ndarray, bands: list[str]
) -> list[dict[str, Any]]:
    """Diagnose out-of-range fractions and their band residuals.

    Args:
        pixels: Pixel-by-band reflectance observations.
        endmembers: Band-by-class reflectance matrix with columns in CLASSES order.
        bands: Band names in pixel column order.

    Returns:
        Rows in class order, low then high, with counts, shares and mean FCLS residuals.
    """
    if len(bands) != pixels.shape[1]:
        raise ValueError("bands must match the number of pixel columns")
    fractions, _ = fcls(pixels, endmembers)
    sto = sto_fractions(pixels, endmembers)
    residuals = pixels - fractions @ endmembers.T
    n = len(pixels)
    rows: list[dict[str, Any]] = []
    for i, name in enumerate(CLASSES):
        low = sto[:, i] < -_RANGE_TOL
        high = sto[:, i] > 1 + _RANGE_TOL
        for side, mask in (("low", low), ("high", high)):
            n_px = int(mask.sum())
            means = (
                residuals[mask].mean(axis=0) if n_px else np.full(len(bands), np.nan)
            )
            row = {
                "class": name,
                "side": side,
                "n_px": n_px,
                "share": n_px / n if n else np.nan,
            }
            row.update(
                {
                    f"resid_{band}": float(mean)
                    for band, mean in zip(bands, means, strict=True)
                }
            )
            rows.append(row)
    return rows


# --------------------------------------------------------------------------- #
# Endmember selection                                                         #
# --------------------------------------------------------------------------- #


def _nd(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        return (a - b) / (a + b)


def candidates(
    refl: np.ndarray,
    bands: list[str],
    woody_gv: np.ndarray,
    woody_nonwoody: np.ndarray,
    chm_valid: np.ndarray,
    *,
    band_map: dict[str, str] = S2_BAND_MAP,
    chm_valid_min: float = 0.9,
    gv_woody_min: float = 0.9,
    gv_ndvi_top: float = 0.05,
    npv_ndvi_max: float = 0.3,
    npv_ndti_top: float = 0.10,
    soil_ndvi_max: float = 0.2,
    soil_mndwi_max: float = 0.0,
    soil_ndti_bottom: float = 0.10,
) -> dict[str, np.ndarray]:
    """Select GV, NPV and Soil candidates from pooled pixels.

    Args:
        refl: Reflectance in (pixels, bands).
        bands: Reflectance band names in column order.
        woody_gv: Woody fractions at the GV canopy height, aligned with refl.
        woody_nonwoody: Woody fractions at the non-woody height, aligned with refl.
        chm_valid: Valid CHM fractions aligned with refl.
        band_map: Logical reflectance band names mapped to names in bands.
        chm_valid_min: Minimum valid CHM fraction.
        gv_woody_min: Minimum woody fraction for GV.
        gv_ndvi_top: Share of woody pixels to keep by highest NDVI.
        npv_ndvi_max: Maximum NDVI for NPV.
        npv_ndti_top: Share of eligible NPV pixels to keep by highest NDTI.
        soil_ndvi_max: Maximum NDVI for Soil.
        soil_mndwi_max: Exclusive upper MNDWI limit for Soil.
        soil_ndti_bottom: Share of eligible Soil pixels to keep by lowest NDTI.

    Returns:
        Boolean masks keyed by GV, NPV and Soil.
    """
    b = {name: refl[:, i] for i, name in enumerate(bands)}
    ndvi = _nd(b[band_map["nir"]], b[band_map["red"]])
    ndti = _nd(b[band_map["swir1"]], b[band_map["swir2"]])
    mndwi = _nd(b[band_map["green"]], b[band_map["swir1"]])
    ok = (chm_valid >= chm_valid_min) & np.isfinite(ndvi) & np.isfinite(ndti)

    def top(mask: np.ndarray, x: np.ndarray, share: float) -> np.ndarray:
        if not mask.any():
            return mask
        return mask & (x >= np.quantile(x[mask], 1 - share))

    def bottom(mask: np.ndarray, x: np.ndarray, share: float) -> np.ndarray:
        if not mask.any():
            return mask
        return mask & (x <= np.quantile(x[mask], share))

    woody = ok & (woody_gv >= gv_woody_min)
    open_ = ok & (woody_nonwoody == 0)
    npv = open_ & (ndvi <= npv_ndvi_max)
    soil = open_ & (ndvi <= soil_ndvi_max) & (mndwi < soil_mndwi_max)
    return {
        "GV": top(woody, ndvi, gv_ndvi_top),
        "NPV": top(npv, ndti, npv_ndti_top),
        "Soil": bottom(soil, ndti, soil_ndti_bottom),
    }


def _plane_distance(x: np.ndarray, others: np.ndarray) -> np.ndarray:
    """Measure distance from each spectrum to the span through the origin."""
    if others.shape[1] == 0:
        return np.linalg.norm(x, axis=1)
    q, _ = np.linalg.qr(others)
    return np.linalg.norm(x - (x @ q) @ q.T, axis=1)


def vertex_spectra(
    pools: dict[str, np.ndarray],
    fixed: dict[str, np.ndarray],
    top: float,
    min_px: int,
) -> tuple[dict[str, np.ndarray], int, bool]:
    """Find robust simplex vertices with Shade at zero reflectance.

    Args:
        pools: Candidate pixel-by-band spectra keyed by derived class.
        fixed: Fixed spectra by class, including borrowed spectra used in the planes.
        top: Share farthest from the plane of the other spectra and Shade, or 1 for the full-pool median.
        min_px: Minimum pixels in the median, capped at the pool size.

    Returns:
        Spectra keyed by class, iteration count and convergence flag.
    """
    spec = {c: np.median(p, axis=0) for c, p in pools.items()}
    if top >= 1.0:
        return spec, 0, True
    for it in range(1, VERTEX_MAX_ITER + 1):
        before = {c: s.copy() for c, s in spec.items()}
        for c, pool in pools.items():
            others = [s for o, s in {**fixed, **spec}.items() if o != c]
            d = _plane_distance(pool, np.column_stack(others) if others else pool[:0].T)
            k = min(len(pool), max(int(np.ceil(top * len(pool))), min_px))
            spec[c] = np.median(pool[np.argsort(d, kind="stable")[-k:]], axis=0)
        if all(np.max(np.abs(spec[c] - before[c])) <= VERTEX_TOL for c in spec):
            return spec, it, True
    return spec, VERTEX_MAX_ITER, False
