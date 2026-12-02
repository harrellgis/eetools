# Plan: Masking wrappers become aliases of the shared functions (#117)

Small path (chore). Budget: ~30 lines added (code + tests), ~150 removed.

**Goal:** the per-sensor mask wrappers in `sensors/{landsat,hls,sentinel}/masking.py` become plain aliases or `functools.partial`s of `sensors/masking.py`, under the same public names. Remove the no-op `landsat.masking.mask_edges`.

**Acceptance:**
- Every name listed below still imports from its sensor module, and positional calls behave as before.
- Each alias points at the shared function, and each partial carries the sensor's NIR band from `*_BAND_MAP["nir"]` in `constants.py`. Pure tests check this.
- The existing synthetic `ee` masking tests pass (EECU approved by the user).
- `factory-check` passes, and CHANGELOG `[Unreleased]` records the API deltas.

## Re-verified against main (0f58443)
| Item | Now | Becomes |
|---|---|---|
| `apply_water_mask` (landsat, hls, sentinel) | wrapper, same signature | `from eetools.sensors.masking import apply_water_mask` |
| `apply_cld_shdw_mask` (landsat, hls, sentinel) | wrapper of `apply_cloud_mask` | `apply_cld_shdw_mask = _masking.apply_cloud_mask` (gains optional `mask_band="cloudmask"`) |
| `build_landsat_non_water_mask` | wrapper, same signature | `= _masking.build_non_water_mask` |
| `build_l8_non_water_mask` / `build_s2_…` / `build_hls_…` | wrapper, first param `l8_/s2_/hls_collection` | `partial(_masking.build_non_water_mask, nir_band=<SENSOR>_BAND_MAP["nir"])`; first param becomes `collection` |
| `landsat.masking.mask_edges` | `return image` | removed, along with its two `.map(mask_edges)` calls and its test (user decision) |

No dropped items. Callers (rg across ~/Repos, excluding the NS fork): internal preprocessing calls only, plus tgbs_rs `predictors.py:532`, which calls sentinel `apply_cld_shdw_mask(img)` positionally. That still works. No keyword callers of `l8_/s2_/hls_collection=`.

## Reuse map
- `src/eetools/sensors/masking.py:45 build_non_water_mask`, `:77 apply_water_mask`, `:90 apply_cloud_mask`: the shared implementations.
- `constants.py` `S2_BAND_MAP`, `L8_BAND_MAP`, `HLS_BAND_MAP` `["nir"]` (B8 / SR_B5 / NIR, the same values as today's literals).

## Tasks
### 1. Aliases + mask_edges removal
- Files: `sensors/{landsat,hls,sentinel}/masking.py`, `tests/test_masking.py`, `tests/test_landsat.py`, `CHANGELOG.md`
- Test first: `test_sensor_mask_aliases` (pure) asserts `apply_water_mask` and `apply_cld_shdw_mask` in each sensor module `is` the shared function, `build_landsat_non_water_mask is build_non_water_mask`, and each partial has `.func is build_non_water_mask` and `.keywords == {"nir_band": <BAND_MAP nir>}`. Delete `test_l8_mask_edges_is_identity`.
- Verify: `factory-check --quick`; `uv run pytest -q -m "ee and not slow" tests/test_masking.py tests/test_landsat.py tests/test_sentinel.py tests/test_hls.py`
- Est: ~30 lines

## Risks / open points
- `partial` objects show no per-sensor docstring in pdoc. The shared function's docstring covers them. Accepted per the issue.
- Renaming the first parameter to `collection` and adding `mask_band` are API deltas. No callers are affected; both are noted in the CHANGELOG.
