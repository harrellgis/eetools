"""Compute sensor-agnostic GLCM (Haralick) and first-order neighbourhood texture.
Apply to sensor composites with calc_texture; bands use the <band>_<metric>_r<radius> naming scheme.
References: Silveira et al. (2026), Haralick et al. (1973), and Hall-Beyer (2017).
"""

from collections.abc import Sequence

import ee

from eetools.constants import (
    DEFAULT_GLCM_METRICS,
    FIRST_ORDER_STATS,
    GLCM_EQUIVALENT_METRICS,
    GLCM_METRICS,
    GLCM_UNCOMPUTED_METRICS,
    TEXTURE_MAX_QUANT_LEVELS,
    TEXTURE_MAX_RADIUS,
    TEXTURE_MIN_QUANT_LEVELS,
    TEXTURE_QUANT_LEVELS,
    TEXTURE_VALUE_RANGES,
)

ValueRange = tuple[float, float]


# --------------------------------------------------------------------------- #
# Pure-Python helpers (no Earth Engine session required)                       #
# --------------------------------------------------------------------------- #
def glcm_radius(window_m: float, scale_m: float) -> int:
    """Convert a ground window width to a neighbourhood radius in pixels.
    The window is (2r + 1) pixels wide, so r = round((window_m / scale_m - 1) / 2).

    Args:
        window_m: Ground window width in metres.
        scale_m: Texture computation and export pixel size in metres.

    Returns:
        Radius in pixels in [1, TEXTURE_MAX_RADIUS].

    Raises:
        ValueError: If either argument is nonpositive or the resulting radius is outside the allowed range.
    """
    if window_m <= 0 or scale_m <= 0:
        raise ValueError(
            f"window_m and scale_m must be positive, got {window_m} and {scale_m}."
        )
    radius = round((window_m / scale_m - 1) / 2)
    if radius < 1:
        raise ValueError(
            f"window_m={window_m} at scale_m={scale_m} gives radius {radius}; the window "
            f"must be at least 3 pixels wide ({3 * scale_m} m)."
        )
    if radius > TEXTURE_MAX_RADIUS:
        raise ValueError(
            f"window_m={window_m} at scale_m={scale_m} gives radius {radius}, above "
            f"TEXTURE_MAX_RADIUS={TEXTURE_MAX_RADIUS}; use a coarser scale or a smaller window."
        )
    return radius


def validate_glcm_metrics(metrics: Sequence[str]) -> tuple[str, ...]:
    """Validate a GLCM metric selection.

    Args:
        metrics: GLCM metric suffixes, e.g. ``("idm", "ent")``.

    Returns:
        tuple of the validated metric names, in the given order.

    Raises:
        ValueError: If a metric is unknown, is ``maxcorr`` (never computed), appears
            twice, or both members of an equivalent pair (``contrast``/``inertia``) are
            requested.
    """
    metrics = tuple(metrics)
    for m in metrics:
        if m in GLCM_UNCOMPUTED_METRICS:
            raise ValueError(f"{m} is not computed by glcmTexture (always 0).")
        if m not in GLCM_METRICS:
            raise ValueError(
                f"Unknown GLCM metric {m!r}; expected one of {GLCM_METRICS}."
            )
    if len(set(metrics)) != len(metrics):
        raise ValueError(f"Duplicate GLCM metrics in {metrics}.")
    for pair in GLCM_EQUIVALENT_METRICS:
        if set(pair) <= set(metrics):
            raise ValueError(
                f"GLCM metrics {pair} are the same quantity; request only one of them."
            )
    return metrics


def validate_first_order_stats(stats: Sequence[str]) -> tuple[str, ...]:
    """Validate a first-order texture statistic selection.

    Args:
        stats: Statistics from ``FIRST_ORDER_STATS`` (``mean``, ``sd``, ``ent1``).

    Returns:
        tuple of the validated statistic names, in the given order.

    Raises:
        ValueError: If a statistic is unknown or appears twice.
    """
    stats = tuple(stats)
    for s in stats:
        if s not in FIRST_ORDER_STATS:
            raise ValueError(
                f"Unknown first-order stat {s!r}; expected one of {FIRST_ORDER_STATS}."
            )
    if len(set(stats)) != len(stats):
        raise ValueError(f"Duplicate first-order stats in {stats}.")
    return stats


def texture_band_name(band: str, metric: str, radius: int) -> str:
    """Build the output band name for a texture metric.

    Args:
        band: Input band name, e.g. ``"EVI"``.
        metric: GLCM metric or first-order statistic, e.g. ``"idm"``.
        radius: Neighbourhood radius in pixels.

    Returns:
        str ``<band>_<metric>_r<radius>``, e.g. ``"EVI_idm_r2"``.
    """
    return f"{band}_{metric}_r{radius}"


def _validate_levels(levels: int) -> None:
    if not TEXTURE_MIN_QUANT_LEVELS <= levels <= TEXTURE_MAX_QUANT_LEVELS:
        raise ValueError(
            f"levels must be in [{TEXTURE_MIN_QUANT_LEVELS}, {TEXTURE_MAX_QUANT_LEVELS}], "
            f"got {levels}."
        )


def _validate_radius(radius: int) -> None:
    if not 1 <= radius <= TEXTURE_MAX_RADIUS:
        raise ValueError(f"radius must be in [1, {TEXTURE_MAX_RADIUS}], got {radius}.")


def _resolve_value_range(
    band: str, value_ranges: dict[str, ValueRange] | None
) -> ValueRange:
    """Return the fixed quantization range for a band (caller override first)."""
    if value_ranges and band in value_ranges:
        lo, hi = value_ranges[band]
    elif band in TEXTURE_VALUE_RANGES:
        lo, hi = TEXTURE_VALUE_RANGES[band]
    else:
        raise ValueError(
            f"No default quantization range for band {band!r}. Pass a fixed range via "
            "value_ranges, derived once over the WHOLE study domain (e.g. with "
            "eetools.utils.get_collection_min_max), never per image or per site."
        )
    if lo >= hi:
        raise ValueError(
            f"Invalid value range for {band!r}: ({lo}, {hi}); need lo < hi."
        )
    return float(lo), float(hi)


def _as_list(value: str | Sequence[str]) -> list[str]:
    return [value] if isinstance(value, str) else list(value)


# --------------------------------------------------------------------------- #
# Earth Engine functions (lazy, server-side)                                   #
# --------------------------------------------------------------------------- #
def quantize_band(
    image: ee.Image,
    band: str,
    value_range: ValueRange | None = None,
    levels: int = TEXTURE_QUANT_LEVELS,
) -> ee.Image:
    """Quantize one band to integer gray levels against a fixed range.
    Clamp to value_range, then stretch to [0, levels - 1].

    Args:
        image: Source containing the band to quantize.
        band: Source and output band name.
        value_range: Fixed (lo, hi) bounds shared across sites and dates; None uses TEXTURE_VALUE_RANGES[band].
            Use eetools.utils.get_collection_min_max over the study domain to derive custom bounds.
        levels: Gray level count in [TEXTURE_MIN_QUANT_LEVELS, TEXTURE_MAX_QUANT_LEVELS], default 256.

    Returns:
        One uint8 band with the original name.

    Raises:
        ValueError: If levels is out of bounds, no range is available, or lo >= hi.
    """
    _validate_levels(levels)
    lo, hi = _resolve_value_range(band, {band: value_range} if value_range else None)
    return (
        image.select(band)
        .clamp(lo, hi)
        .unitScale(lo, hi)
        .multiply(levels - 1)
        .round()
        .toUint8()
        .rename(band)
    )


def calc_glcm_texture(
    image: ee.Image,
    bands: str | Sequence[str],
    radius: int,
    metrics: Sequence[str] = DEFAULT_GLCM_METRICS,
    value_ranges: dict[str, ValueRange] | None = None,
    levels: int = TEXTURE_QUANT_LEVELS,
    prequantized: bool = False,
) -> ee.Image:
    """Compute GLCM (Haralick) texture by averaging four directions at distance one pixel.
    Masked pixels are excluded from pair counts, so values within radius pixels of a mask edge are biased.

    Args:
        image: Source containing the bands to texture.
        bands: Source band names.
        radius: Radius in pixels at the requested scale (window width 2 * radius + 1); see calc_texture.
        metrics: GLCM suffixes, default ('idm', 'ent'); 'maxcorr' and 'inertia' are rejected.
        value_ranges: Per-band (lo, hi) overrides for quantize_band.
        levels: Gray level count for quantize_band, default 256.
        prequantized: True skips quantize_band and requires integer input; glcmTexture raises on floats.

    Returns:
        Texture-only <band>_<metric>_r<radius> bands with input properties, including system:time_start.

    Raises:
        ValueError: On invalid metrics, radius, levels or value ranges.
    """
    metrics = validate_glcm_metrics(metrics)
    if not metrics:
        raise ValueError("metrics must name at least one GLCM metric.")
    _validate_radius(radius)
    band_list = _as_list(bands)

    if prequantized:
        quantized = image.select(band_list)
    else:
        quantized = ee.Image.cat(
            [
                quantize_band(image, b, _resolve_value_range(b, value_ranges), levels)
                for b in band_list
            ]
        )

    src = [f"{b}_{m}" for b in band_list for m in metrics]
    dst = [texture_band_name(b, m, radius) for b in band_list for m in metrics]
    texture = quantized.glcmTexture(size=radius, average=True).select(src, dst)
    return ee.Image(texture.copyProperties(image, image.propertyNames()))


def calc_first_order_texture(
    image: ee.Image,
    bands: str | Sequence[str],
    radius: int,
    stats: Sequence[str] = ("mean", "sd"),
    value_ranges: dict[str, ValueRange] | None = None,
    levels: int = TEXTURE_QUANT_LEVELS,
) -> ee.Image:
    """Compute first-order texture statistics in a square neighbourhood.

    Args:
        image: Source containing the bands to texture.
        bands: Source band names.
        radius: Radius in pixels (window width 2 * radius + 1).
        stats: 'mean' and 'sd' use raw values and are the defaults; 'ent1' computes entropy from quantized integers.
        value_ranges: Per-band (lo, hi) quantization overrides for 'ent1'.
        levels: Gray level count for 'ent1', default 256.

    Returns:
        Texture-only <band>_<stat>_r<radius> bands with input properties, including system:time_start.

    Raises:
        ValueError: On invalid stats, radius, levels or (for 'ent1') value ranges.
    """
    stats = validate_first_order_stats(stats)
    if not stats:
        raise ValueError("stats must name at least one first-order statistic.")
    _validate_radius(radius)
    kernel = ee.Kernel.square(radius, "pixels")
    band_list = _as_list(bands)

    mean_sd = ee.Reducer.mean().combine(ee.Reducer.stdDev(), sharedInputs=True)

    out: list[ee.Image] = []
    for b in band_list:
        per_stat: dict[str, ee.Image] = {}
        if "mean" in stats or "sd" in stats:
            neigh = image.select([b]).reduceNeighborhood(reducer=mean_sd, kernel=kernel)
            per_stat["mean"] = neigh.select(f"{b}_mean")
            per_stat["sd"] = neigh.select(f"{b}_stdDev")
        if "ent1" in stats:
            q = quantize_band(image, b, _resolve_value_range(b, value_ranges), levels)
            per_stat["ent1"] = q.entropy(kernel)
        out.extend(per_stat[s].rename(texture_band_name(b, s, radius)) for s in stats)

    texture = ee.Image.cat(out)
    return ee.Image(texture.copyProperties(image, image.propertyNames()))


def calc_texture(
    image: ee.Image,
    bands: str | Sequence[str],
    window_m: float | Sequence[float],
    scale_m: float,
    glcm_metrics: Sequence[str] = DEFAULT_GLCM_METRICS,
    first_order: Sequence[str] = (),
    mask: ee.Image | None = None,
    value_ranges: dict[str, ValueRange] | None = None,
    levels: int = TEXTURE_QUANT_LEVELS,
    pin_scale: bool = False,
    crs: str | None = None,
    *,
    erode_mask_edges: bool = False,
) -> ee.Image:
    """Compute GLCM and first-order texture at one or more ground window sizes.
    For vegetation heterogeneity texture a same-season index composite (EVI, or NDVI in haze), not a single reflectance band.
    Buffer the AOI by at least the window half-width, compute texture, then clip.

    Args:
        image: Source containing the bands to texture; its projection is left unchanged.
        bands: Source band names.
        window_m: Required ground widths in metres; each gives bands at its glcm_radius for scale_m.
            Typical windows: 3–7 px within habitats, >15 px across classes or homogeneous grass, or wildlife home-range width.
        scale_m: Pixel size in metres used to size the window; export or sample at this scale when unpinned.
        glcm_metrics: GLCM suffixes, default ('idm', 'ent'); pass an empty selection to skip GLCM.
        first_order: Statistics from ('mean', 'sd', 'ent1'); None requests no first-order bands.
        mask: Applied before texture (e.g. roads, built-up, water); fewer GLCM pairs bias values near mask edges.
        value_ranges: Per-band (lo, hi) quantization overrides.
        levels: Gray level count, default 256.
        pin_scale: True reprojects only the output to crs at scale_m, preserving ground extent for display
            and for reduceRegion or sampling at other scales (about 55% more EECU at 10 m); False uses the request grid.
        crs: Output CRS when pinning; None uses the first band's CRS. Specify for composites (default EPSG:4326).
        erode_mask_edges: Mask texture within each window's radius of any input mask or footprint edge.

    Returns:
        Texture-only <band>_<metric>_r<radius> bands (GLCM then first-order per window) with input properties plus texture_window_m, texture_radius_px, texture_scale_m, texture_levels, texture_value_ranges, texture_pinned and texture_mask_eroded.

    Raises:
        ValueError: If no metrics or stats are requested, windows share a radius, or any window, metric, stat, level or range is invalid.
    """
    band_list = _as_list(bands)
    windows = [float(window_m)] if isinstance(window_m, int | float) else list(window_m)
    glcm_metrics = validate_glcm_metrics(glcm_metrics)
    first_order = validate_first_order_stats(first_order)
    if not glcm_metrics and not first_order:
        raise ValueError("Request at least one GLCM metric or first-order statistic.")
    _validate_levels(levels)

    radii = [glcm_radius(w, scale_m) for w in windows]
    if len(set(radii)) != len(radii):
        raise ValueError(
            f"window_m={windows} map to duplicate radii {radii} at scale_m={scale_m}."
        )

    # Validate ranges up front for every band that gets quantized.
    quantized_bands = band_list if (glcm_metrics or "ent1" in first_order) else []
    ranges = {b: _resolve_value_range(b, value_ranges) for b in quantized_bands}

    source = image.updateMask(mask) if mask is not None else image
    valid = (
        source.select(band_list).mask().reduce(ee.Reducer.min()).unmask(0, False)
        if erode_mask_edges
        else None
    )

    parts = []
    for r in radii:
        window_parts = []
        if glcm_metrics:
            window_parts.append(
                calc_glcm_texture(source, band_list, r, glcm_metrics, ranges, levels)
            )
        if first_order:
            window_parts.append(
                calc_first_order_texture(
                    source, band_list, r, first_order, ranges, levels
                )
            )
        if valid is not None:
            eroded = valid.focalMin(r, "square", "pixels")
            window_parts = [part.updateMask(eroded) for part in window_parts]
        parts.extend(window_parts)
    texture = ee.Image.cat(parts)

    if pin_scale:
        target_crs = crs or image.select(band_list[0]).projection().crs()
        texture = texture.reproject(crs=target_crs, scale=scale_m)

    texture = ee.Image(texture.copyProperties(image, image.propertyNames()))
    return texture.set(
        {
            "texture_window_m": windows,
            "texture_radius_px": radii,
            "texture_scale_m": scale_m,
            "texture_levels": levels,
            "texture_value_ranges": {b: list(v) for b, v in ranges.items()},
            "texture_pinned": pin_scale,
            "texture_mask_eroded": erode_mask_edges,
        }
    )


def add_texture_to_collection(
    collection: ee.ImageCollection, **calc_texture_kwargs
) -> ee.ImageCollection:
    """Append calc_texture bands to every image of a composite collection, never a scene-level collection.

    Args:
        collection: Per-period composites from build_period_composites, such as peak-greenness or same-season composites.
        **calc_texture_kwargs: Forwarded to calc_texture; bands, window_m and scale_m are required.

    Returns:
        Composites with texture bands appended and image properties preserved, including system:time_start.

    Raises:
        ValueError: At call time if calc_texture argument validation fails during client-side map tracing.
    """

    def _add(img: ee.Image) -> ee.Image:
        img = ee.Image(img)
        return img.addBands(calc_texture(img, **calc_texture_kwargs))

    return ee.ImageCollection(collection).map(_add)
