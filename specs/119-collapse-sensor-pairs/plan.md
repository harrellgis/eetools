# Plan: Collapse duplicated sensor pairs (#119)

Small path (chore, decisions answered by the user). Budget: ~120 lines added (code + tests), ~200 removed.

**Goal:** one implementation each for the HLS L30/S30 pairs, the DSWx HLS/S1 getters, the in-year season check and window, and dB↔linear conversion. Public names and signatures are unchanged, except the additions listed below.

**Acceptance:**
- HLS: `get_hls_{l30,s30}_col`, `build_cloudfree_hls_{l30,s30}_col`, `harmonize_hls_{l30,s30}_bands`, `process_hls_{l30,s30}_image` and `get_hls_{l30,s30}_collection` are one-call wrappers of private generics that take the collection ID and/or source band list. Serialized graphs are identical to main.
- DSWx: `get_dswx_{hls,s1}_collection` are one-call wrappers of one private getter that takes the collection ID, valid max and sensor label. Graphs are identical to main.
- Season: a public `utils.validate_season_months(months, name="months") -> (start, end)` (PALSAR's checks: length 2, range 1–12, no year crossing, with the arg name in each message) and `utils.get_season_window(year, start_month, end_month) -> (ee.Date, ee.Date)` (end exclusive). `compositing.build_seasonal_composites` and `sentinel1.build_seasonal_s1_timescan` use both (`name="season_months"`). `palsar2_scansar_composite` uses the validator but keeps its calendarRange filter and `start_month`/`end_month` properties. The compositing and S1 graphs are identical to main.
- dB: public `utils.db_to_linear` / `utils.linear_to_db`, which keep band names and `system:time_start`. `sentinel1.timescan.db_to_linear` stays importable (a re-export). PALSAR's `_db_to_linear` / `_linear_to_db` are removed in favour of these. `palsar2_scansar_composite(..., linear=False)`: when True, backscatter stays in linear power and `backscatter_unit` is 'linear'. Closes #74.
- The synthetic `ee` tests pass (EECU approved by the user). `factory-check` passes. The CHANGELOG records the additions and the changed error text.

## Re-verified against main (d3006bd)
- HLS: the 5 pairs (`sensors/hls/masking.py:42,64,123,143`, `preprocessing.py:82,101,120,143,166,191`) differ only in the collection ID and source band list.
- DSWx: `sensors/dswx/preprocessing.py` getters differ only in the collection ID, valid max and validate call.
- Season: compositing `:623-636` and S1 `timescan.py:14-19,152-156` have the same check and window. PALSAR `_check_months` (`palsar/preprocessing.py:257`) is stricter. Existing S1 tests match `"season_months"` in the message (kept via `name=`).
- dB: S1 public `db_to_linear` (`timescan.py:36`); PALSAR private pair (`palsar/preprocessing.py:53,62`); tgbs_rs `jobs/structure.py:260` converts the composite back to linear.
- Out of scope: cross-year seasons (tgbs_rs#82), and the tgbs_rs switch to `linear=True` (separate repo, after a release).

## Tasks
### 1. HLS + DSWx generics
- Files: `sensors/hls/masking.py`, `sensors/hls/preprocessing.py`, `sensors/dswx/preprocessing.py`, tests (pure delegation tests only if cheap; the graph check is the real gate)
- Verify: `factory-check --quick`; graph identity vs main (done by Claude)
### 2. Season validator + window
- Files: `utils.py`, `compositing.py`, `sensors/sentinel1/timescan.py`, `sensors/palsar/preprocessing.py`, `tests/test_utils.py` (pure tests for `validate_season_months`)
- Verify: `factory-check --quick`; pure tests; graph identity for compositing and S1
### 3. dB helpers + PALSAR `linear`
- Files: `utils.py`, `sensors/sentinel1/timescan.py`, `sensors/palsar/preprocessing.py`, tests (ee synthetic: round trip, band names, time_start; composite `linear=True` value and unit), `CHANGELOG.md`
- Verify: `factory-check --quick`; `-m "ee and not slow"` on the affected files

## Risks
- Editing long docstrings (DSWx getters, `palsar2_scansar_composite`) brings them into the bloat check's scope. Trim them to summary + 2 prose lines, moving the facts into Args/Returns lines.

## Deviations (recorded at review)
- HLS: `build_cloudfree_hls_{l30,s30}_col` keep their 3-line Fmask chain over the public `get_hls_*_col`, and `get_hls_{l30,s30}_collection` keep a 2-line build-then-map over `_process_hls_image`. Collapsing these into one generic would need a 7-argument helper (the PLR0913 limit), or tuple-packed arguments to dodge it.
- DSWx: each public getter validates its own date range, then calls `_get_dswx_collection(collection_id, aoi, start, end, valid_max | None)`. The generic doesn't take the label or validator, for the same argument-count reason.
- The pure season tests live in `tests/test_season_months.py`, because `tests/test_utils.py` is module-marked `ee`.
