# Removed docstring rationale

## src/eetools/sensors/indices.py

- `src/eetools/sensors/indices.py:<module>` These follow the Awesome Spectral Indices (ASI) standard — Montero et al. 2023, *Scientific Data* (doi:10.1038/s41597-023-02096-0) — the catalogue behind the ``spyndex``/``eemont`` ecosystem.
- `src/eetools/sensors/indices.py:<module>` eetools computes them natively (server-side ``ee.Image`` ops) rather than depending on spyndex; each function's docstring records the canonical ASI ``short_name`` and the original-paper reference so the formulas stay traceable to the standard.
- `src/eetools/sensors/indices.py:calc_bsi` Uses .expression() rather than normalizedDifference because the numerator and denominator are band sums and BSI is validly negative over vegetated surfaces.
- `src/eetools/sensors/indices.py:calc_msavi2` Unlike SAVI it needs no tunable L — the soil-adjustment is derived inductively — which suits mixed grassland/bare-soil conditions where a fixed L is hard to choose.
- `src/eetools/sensors/indices.py:calc_msavi2` Uses .expression() (a square root over band sums, not a normalized difference).
- `src/eetools/sensors/indices.py:calc_ci_red_edge` Uses .expression() (a band ratio, not a normalized difference) and, like NDRE, needs a red-edge band, so it computes only where the band map has 'red_edge' (Sentinel-2, HLS S30).

## src/eetools/sensors/texture.py

- `src/eetools/sensors/texture.py:<module>` It wraps ``ee.Image.glcmTexture`` and ``reduceNeighborhood`` to remove GEE's failure modes.
- `src/eetools/sensors/texture.py:<module>` ``maxcorr`` is emitted but never computed, and ``inertia`` duplicates ``contrast``; both are rejected at validation time.
- `src/eetools/sensors/texture.py:<module>` Pinning the input (``reproject``/``setDefaultProjection``) does not fix this; only reprojecting the texture output does, which :func:`calc_texture` offers via ``pin_scale=True``.
- `src/eetools/sensors/texture.py:glcm_radius` The same ``window_m`` gives extent-matched windows across sensors, e.g. 750 m -> r=37 at 10 m, r=12 at 30 m, r=1 at 250 m.
- `src/eetools/sensors/texture.py:calc_first_order_texture` ``mean`` and ``sd`` are computed on the **unquantized** band with a combined ``reduceNeighborhood``; ``ent1`` (first-order entropy) runs ``ee.Image.entropy`` on the **quantized** band, which also needs integer input.
- `src/eetools/sensors/texture.py:calc_first_order_texture` Variance is omitted because it is redundant with ``sd``.
- `src/eetools/sensors/texture.py:calc_texture` The main texture entry point.
- `src/eetools/sensors/texture.py:calc_texture` ``window_m`` has no default; choose it from the ecological scale:
- `src/eetools/sensors/texture.py:calc_texture` For map display or ``reduceRegion``/sampling at any other scale, set ``pin_scale=True`` (about 55% more EECU on a 10 m export, where it changes nothing).
- `src/eetools/sensors/texture.py:calc_texture` The input is NOT reprojected: pinning the input does not fix the window extent and only adds cost.

## src/eetools/sensors/masking.py

- `src/eetools/sensors/masking.py:<module>` The spectral water mask and the mask-application logic are identical for Sentinel-2, Landsat, and HLS apart from the NIR band name, so they live here and each sensor module wraps them with its band name.
- `src/eetools/sensors/masking.py:<module>` Keeping one implementation means a threshold or logic change happens in exactly one place.

## src/eetools/sensors/sentinel/masking.py

- `src/eetools/sensors/sentinel/masking.py:<module>` ``s2cloudless``: s2cloudless probability > ``CLD_PRB_THRESH`` plus a dark-NIR shadow projection and morphological opening (the eetools default before 0.11.0).
- `src/eetools/sensors/sentinel/masking.py:add_cs_plus_mask` Cloud Score+ already scores shadows, haze and thin cirrus, so no shadow projection or morphology is applied (Google's recommended usage).

## src/eetools/sensors/sentinel1/timescan.py

- `src/eetools/sensors/sentinel1/timescan.py:build_s1_timescan` The band set and order match the GEE book A3.2 mangrove timescans.

## src/eetools/sensors/sentinel1/preprocessing.py

- `src/eetools/sensors/sentinel1/preprocessing.py:get_s1_grd_collection` COPERNICUS/S1_GRD is a heterogeneous collection — scenes vary in polarization, instrument mode, resolution, and orbit pass.
- `src/eetools/sensors/sentinel1/preprocessing.py:get_s1_grd_collection` This filters to a single consistent set (requested polarizations present, one instrument mode, one orbit pass) before selecting the backscatter bands, because mixing them produces band-presence errors and nonsensical composites.
- `src/eetools/sensors/sentinel1/preprocessing.py:get_s1_grd_collection` No spectral indices are added (SAR backscatter is not reflectance).

## src/eetools/sensors/sentinel1/masking.py

- `src/eetools/sensors/sentinel1/masking.py:apply_speckle_filter` GRD scenes are calibrated and terrain-corrected but not speckle-filtered.
- `src/eetools/sensors/sentinel1/masking.py:apply_speckle_filter` A focal median suppresses speckle while preserving edges and, because the median commutes with the monotonic dB log transform, it is unbiased in dB (unlike a focal mean, which would need to be computed in linear power space to avoid bias).

## src/eetools/sensors/dswx/masking.py

- `src/eetools/sensors/dswx/masking.py:mask_invalid_classes` (The GEE catalog's S1 sample code wrongly reuses the HLS 252 threshold.)

## src/eetools/sensors/hansen/preprocessing.py

- `src/eetools/sensors/hansen/preprocessing.py:get_forest_change_image` This is the base loader the other functions build on, so the asset is referenced in exactly one place.

## src/eetools/sensors/modis/preprocessing.py

- `src/eetools/sensors/modis/preprocessing.py:get_mcd12q2` Meant for an SOS cross-check, not as the primary SOS.
