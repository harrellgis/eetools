# Plan: annual_region_table: one helper for per-year region tables (#107)

Spec: `spec.md` · Budget: ~35 lines added under `src/` (net negative after the two refactors)

## Reuse map
- `src/eetools/utils.py:233 validate_year_order`: year-order check in the helper.
- `src/eetools/zonal.py:23 _validate_positive`: `scale` check in the helper (message "scale must be positive, got …" still matches existing firms/gedi tests).
- `src/eetools/sensors/firms/preprocessing.py:131-150` and `src/eetools/sensors/gedi/preprocessing.py:176-201`: the per-year loop + `reduceRegions` + row map, lifted verbatim into the helper.
- `src/eetools/zonal.py:252 image_collection_to_region_stats_fc`: `regions_fc` naming and `reduceRegions(collection=regions_fc, ...)` style.

## Tasks
### 1. Add `zonal.annual_region_table`
- Files: `src/eetools/zonal.py`, `tests/test_zonal.py`
- Reuse: `validate_year_order`, `_validate_positive`, the loop from firms/gedi.
- Test first: mock tests (patch `zonal.ee`): builder called once per year in order; `reduceRegions` kwargs `collection`, `reducer`, `scale`, `tileScale`; row property names `region_id`/`year`/`value_name`; bad args raise before `image_for_year` runs. One `ee`-marked synthetic test: two constant images (year → value) over two rectangles, `ee.Reducer.mean()`, check rows by hand.
- Verify: `factory-check --quick` + `uv run pytest -q tests/test_zonal.py -m "not ee"`
- Est: ~35 lines

### 2. Move `firms_counts` and `gedi_footprint_counts` onto it
- Files: `src/eetools/sensors/firms/preprocessing.py`, `src/eetools/sensors/gedi/preprocessing.py`, `tests/test_firms.py`, `tests/test_gedi.py`
- Reuse: `zonal.annual_region_table`.
- Test first: update the two "one unweighted sum per year" mock tests to patch the module's `annual_region_table`, call the passed builder for each year, and assert the same per-year image chain plus helper kwargs (`reducer` = `ee.Reducer.sum().unweighted()`, `scale`, `value_name`, `id_property`). Bad-arg tests unchanged.
- Verify: `factory-check --quick` + `uv run pytest -q tests/test_firms.py tests/test_gedi.py -m "not ee"`
- Est: −40 lines

### 3. Docs (Claude)
- Files: `README.md`, `CHANGELOG.md`
- README: one line in the zonal section; CHANGELOG `[Unreleased]` Added + Changed entries.

## Risks / open points
- `zonal` imports `io` (google-cloud-storage, a core dep); firms/gedi will now import it too. No cycle (`io` imports only `_config`, `constants`).
