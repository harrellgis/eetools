# Spec: annual_region_table: one helper for per-year region tables (#107)

## Goal
The per-year `reduceRegions` long table (`region_id, year, <value>`) is hand-written in `firms_counts` and `gedi_footprint_counts` (and twice in tgbs_rs). Add one public `zonal.annual_region_table` and move both eetools callers onto it with identical output, so tgbs_rs can drop its copies after the next release.

## Scope
- In:
  - `zonal.annual_region_table(image_for_year, regions_fc, start_year, end_year, *, reducer, scale, value_name, id_property="site_id", tile_scale=4) -> ee.FeatureCollection`.
  - `firms_counts` and `gedi_footprint_counts` build their per-year image and call the helper. Public signatures, validation errors, columns, values and row order unchanged.
  - Offline mock tests; one `ee`-marked synthetic test (constant images, hand-computed sums); README line; `CHANGELOG.md` `[Unreleased]` entry.
- Out:
  - tgbs_rs callers (separate tgbs_rs issue after release + repin).
  - Accepting an `ee.ImageCollection` input, multi-band images or multi-output reducers.
  - Renaming `regions` → `regions_fc` in `firms_counts` / `gedi_footprint_counts` (public API).
  - The max/min composite stat (#73). Version bump, tag, release.

## Behaviour
- For each `year` in `start_year..end_year` (Python loop, client-side ints), call `image_for_year(year)` (a single-band `ee.Image`), run `reduceRegions(collection=regions_fc, reducer=reducer, scale=scale, tileScale=tile_scale)`, and map each feature to a geometry-free `ee.Feature(None, {"region_id": f.get(id_property), "year": year, value_name: f.get(<reducer's single output name>)})`. The per-year tables are flattened in year order.
- Output name: read server-side as `ee.List(reducer.getOutputs()).get(0)` (EE names the property after the reducer output for a single-band image, e.g. `sum`), so any single-output reducer works without a `getInfo`.
- Example: `annual_region_table(lambda y: fires_for(y), sites, 2019, 2021, reducer=ee.Reducer.sum().unweighted(), scale=1000, value_name="fire_count")` → 3 × n_sites rows `{region_id, year, fire_count}`.
- Errors (`ValueError`, before any EE call): `end_year < start_year` (`validate_year_order`), `scale <= 0`.
- `firms_counts` gains `tileScale=4` (from the helper default); this changes memory tiling only, not values. `gedi_footprint_counts` already lacked it too; same.

## Acceptance criteria
- [ ] Helper calls `image_for_year` once per year in order, `reduceRegions` with the given reducer/scale/tileScale, and builds rows with `region_id`/`year`/`value_name` → mock test in `tests/test_zonal.py`
- [ ] Helper rejects `end_year < start_year` and `scale <= 0` without calling `image_for_year` → mock test
- [ ] Helper on two constant single-band images over two synthetic regions returns the hand-computed rows → `ee`-marked test in `tests/test_zonal.py` (run only with the user's yes)
- [ ] `firms_counts` / `gedi_footprint_counts` still build the same per-year image (same filterDate windows, unmask, rename / setDefaultProjection) and pass `ee.Reducer.sum().unweighted()`, their scale, and `fire_count` / `n_footprints` to the helper → updated mock tests in `tests/test_firms.py`, `tests/test_gedi.py`
- [ ] Existing bad-arg tests for both still pass unchanged
- [ ] `uv run pytest -q -m "not ee"` passes; `factory-check` PASS; CI green

## Decisions from the interview
- Input → per-year builder `image_for_year: Callable[[int], ee.Image]`, single-band (user, 2026-12-03, on the issue).
- Signature → `annual_region_table(image_for_year, regions_fc, start_year, end_year, *, reducer, scale, value_name, id_property="site_id", tile_scale=4)`; rows `region_id, year, <value_name>` (user, on the issue).
- Scope → eetools only; refactor `firms_counts` and `gedi_footprint_counts` with identical output; tgbs_rs later (user, on the issue).
- Value property → reducer's single output name read server-side (no `getInfo`); proposed here.
