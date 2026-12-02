# Plan: unreferenced public functions (#122)

**Goal:** resolve decision #122 with the user's split: delete the uncalled helpers now, and keep the two dataset builders and `resample_pixel_resolution`, adding mock tests for them.
**Acceptance:** the deleted names appear nowhere in `src/` or `tests/`; CHANGELOG Unreleased has a `Removed` entry naming each one with its replacement; the three kept functions each have a pure (mock) test that fails if its key call changes; `factory-check` passes.
**Decision (user, 2026-12-02):** "Split". kNDVI stays available through `calc_kndvi_*`; the Landsat validators and `get_l8_sr_cld_col` were already replaced by the generic path (verified below).

Budget: about 60 lines added (tests and CHANGELOG), about 200 removed.

## Re-verification (main @ 4751b0b)
- No callers in eetools `src/`, tests, README or docs, nor in tgbs_rs, CERK or earth_engine. `ns_gee_utils` holds copies of these functions, but it is a fork, not a caller.
- `get_landsat_sr_collection` (`sensors/landsat/preprocessing.py:146`) validates dates via `utils.validate_collection_date_range`; `build_cloudfree_landsat_col` (`sensors/landsat/masking.py:94`) does the filter and cloud mask; `get_l5/l7/l8/l9_sr_collection` all delegate to them.
- kNDVI remains available through `calc_kndvi_fixed_sigma`, `calc_kndvi_est_sigma` and `calc_kndvi_temp_est_sigma` (`sensors/indices.py:310-420`).

## Tasks
### 1. Delete the helpers and record them in the CHANGELOG
- Delete:
  - `sensors/indices.py`: `add_kndvi_est_to_collection`, `add_kndvi_temp_est_to_collection`, `calc_veg_indices`, `VEG_CORE_INDICES`
  - `utils.py`: `join_collections`
  - `sensors/landsat/preprocessing.py`: `validate_l5/l7/l8/l9_sr_date_range`
  - `sensors/landsat/masking.py`: `get_l8_sr_cld_col`
  - `tests/test_indices.py`: `test_calc_veg_indices_band_set`
- Then remove any imports or constants this leaves unused.
- CHANGELOG Unreleased `### Removed`: name each deletion with its replacement (`calc_kndvi_est_sigma` / `calc_kndvi_temp_est_sigma` mapped over the collection; `calc_indices(..., indices=[...])`; `utils.validate_collection_date_range`; `build_cloudfree_landsat_col` / `get_l8_sr_collection`; `join_collections` has no replacement and should be done inline with `ee.Join`).
- Verify: `factory-check --quick`.

### 2. Mock tests for the kept functions
- Files: `tests/test_unreferenced_kept.py` (new, pure, no `ee` marker)
- Tests:
  - `get_mangrove_extent_2020` reads `GMW_2020_COLLECTION` and selects `GMW_BAND` as `"mangrove"`.
  - `get_terraclimate_collection` validates against `TERRACLIMATE_COLLECTION` and maps `scale_terraclimate_image`.
  - `resample_pixel_resolution` builds both branches (a `reduceResolution` mean and a bilinear `resample`) and reprojects at `output_resolution`.
- Patch `ee` on the module under test with `unittest.mock`, following the pattern in `tests/test_landsat_delegation.py`.
- Verify: `uv run pytest -q tests/test_unreferenced_kept.py`, plus the sensitivity check.
