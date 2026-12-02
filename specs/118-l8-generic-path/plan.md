# Plan: Landsat 8 uses the generic Landsat path (#118)

Small path (chore). Budget: ~25 lines added (code + tests), ~40 removed.

**Goal:** the Landsat 8 builders become one-call delegations to the generic Landsat C2 L2 functions, the way Landsat 9 already works. Names, signatures and outputs stay the same.

**Acceptance:**
- `process_l8_image` calls `process_landsat_image(image, L8_BANDS, L8_BAND_MAP, ...)`.
- `get_l8_sr_collection` calls `get_landsat_sr_collection(..., collection_id=L8_SR_COLLECTION, source_bands=L8_BANDS, band_map=L8_BAND_MAP, sensor_label="Landsat 8 SR imagery", ...)`.
- `build_cloudfree_l8sr_col` calls `build_cloudfree_landsat_col(aoi, start_date, end_date, L8_SR_COLLECTION, L8_CLOUD_FILTER)`.
- Pure delegation tests pass. The serialized EE graphs are identical before and after (a one-off check, init only, with no compute or EECU).
- `factory-check` passes.

## Re-verified against main (729f576)
- The generic path produces the same graph: `L8_BANDS` is the same list, `LANDSAT_C2_SCALE_FACTOR`/`ADD_OFFSET` alias the L8 values, `LANDSAT_C2_CLOUD_FILTER` aliases `L8_CLOUD_FILTER`, the date-range label is identical, and the water mask uses `band_map["nir"]` = SR_B5. The no-op `.map(mask_edges)` in `build_cloudfree_landsat_col` was removed in #117. So band order is unchanged.
- **Dropped:** `build_l8_non_water_mask` has been a one-call wrapper of the shared function since #117.
- **Dropped:** `get_l8_sr_cld_col` has no generic counterpart (`build_cloudfree_landsat_col` inlines its filter). It stays as is, and is no longer called by `build_cloudfree_l8sr_col`.

## Reuse map
- `sensors/landsat/preprocessing.py` `process_landsat_image`, `get_landsat_sr_collection`; `get_l9_sr_collection` / `process_l9_image` are the pattern to copy.
- `sensors/landsat/masking.py` `build_cloudfree_landsat_col`.

## Tasks
### 1. Delegate the three L8 builders
- Files: `src/eetools/sensors/landsat/preprocessing.py`, `src/eetools/sensors/landsat/masking.py`, `tests/test_landsat.py`
- Test first: pure tests that monkeypatch the generic function in its module and assert each L8 function forwards the L8 arguments.
- Verify: `factory-check --quick`; `uv run pytest -q -m "not ee" tests/test_landsat.py`
- Est: ~25 lines

## Risks
- None beyond band order, which the graph comparison covers.
