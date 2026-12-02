# Plan: Collapse small repeated helpers across sensors (#120)

Small path (chore, decisions answered by the user). Budget: ~110 lines added (code + tests), ~200 removed.

**Goal:** one helper for each repeated snippet the audit found, with no output change. Public names and signatures are unchanged, except for the additions listed.

**Acceptance:**
- `utils.validate_year_order(start_year, end_year)` raises the existing message `end_year (X) must be >= start_year (Y).`, and every inline copy uses it (firms, gedi, modis ×2, chirps ×3, terraclimate, and `utils.validate_collection_year_range`).
- `utils.set_year(image, year)` sets `year` and a 1 January `system:time_start`. It's used by esa_cci_biomass, the modis MCD12Q2 year builder, canopy_height ECHOSAT and palsar yearly.
- `hansen.get_tree_cover_mask(aoi=None, threshold=...)`: `aoi` becomes optional (unclipped when None), and the three inline `treecover2000 >= threshold` copies call it.
- `overwrite_fpar_band` uses `calc_fpar`. `calc_embi` uses `calc_mbi` (its MNDWI stays hand arithmetic, because `calc_mndwi`'s normalizedDifference masks valid negatives). The MODIS NBAR builder keeps its hand arithmetic (see Deviations).
- `validate_collection_date_range`, `validate_collection_year_range` and `get_available_window` each make one `getInfo()` (a batched `ee.Dictionary`) instead of 11, 5 and 3. Error messages and the calendar-day logic are unchanged. Date strings are formatted client-side in UTC, the same as `ee.Date.format`'s default.
- The four time-series plot functions share one private helper. Their signatures and figures are unchanged.
- Serialized graphs are identical to main for the hansen, fpar, NBAR, MCD12Q2, ESA CCI, ECHOSAT and PALSAR builders. `calc_embi` is checked by value (its graph changes from arithmetic to expression). The synthetic `ee` tests pass (EECU approved). `factory-check` passes.

## Re-verified against main (fb08eaa)
- Annual tag: 4 copies now (the audit said 6).
- `end_year` check: 9 inline copies + utils.
- Hansen: 3 inline copies (`preprocessing.py:80,104,165`).
- Indices by hand: `calc_embi` (MBI part), `overwrite_fpar_band` (= `calc_fpar` + overwrite), and NBAR `_process` (NDMI, NBR).
- Date validation: `validate_collection_date_range` makes 11 round trips (3 in `get_available_window` + 8).
- Plots: `plot_{single,multi}_metric_{annually,monthly}` differ only in figsize, linewidth, the monthly tick locator/formatter/rotation and the multi legend.
- **Deferred (user decision):** the kNDVI sigma copies touch `add_kndvi_est_to_collection`, which is pending in #122. A note is posted on #122.
- **Dropped (user decision):** Landsat C2 scale/offset. Only 2 uses remain after #118, and both already use the `LANDSAT_C2_*` constants.

## Tasks
### 1. Year helpers (items: end_year check, annual tag)
- Files: `utils.py`, `sensors/{firms,gedi,modis,chirps,terraclimate,esa_cci_biomass,canopy_height,palsar}/preprocessing.py`, `tests/test_year_helpers.py` (pure test for `validate_year_order`)
### 2. Hansen + indices by hand
- Files: `sensors/hansen/preprocessing.py`, `sensors/indices.py`, `sensors/modis/preprocessing.py`, `CHANGELOG.md`
### 3. Batch the date-validation round trips
- Files: `utils.py`, `tests/test_date_validation.py` (the mocked tests must now mock one dictionary `getInfo`)
### 4. Plot pairs
- Files: `visualization/plots.py`

## Deviations (recorded at review)
- NBAR NDMI/NBR stay as hand arithmetic. `calc_ndmi` / `calc_nbr` use normalizedDifference, which returns 0 where both inputs are 0 (the arithmetic masks those pixels) and masks negative inputs, so outputs could differ.
- Tests also changed in `test_canopy_height.py`, `test_palsar.py` (mocks moved to `set_year`), `test_year_range.py` (mocks moved to `_collection_extent`) and `test_indices.py` (EMBI value pin).
- Plots: two small helpers (`_sorted_by_date`, `_finish_axes`) instead of one style-object helper, to stay under the argument-count limit without packing arguments.
