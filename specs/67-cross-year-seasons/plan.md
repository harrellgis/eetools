# Plan: Cross-year seasons in build_seasonal_composites (#67)

Spec: `spec.md` · Budget: ~12 lines added under `src/` (tests and docs not counted)

## Reuse map
- `src/eetools/utils.py:142 validate_season_months`: add the `allow_cross_year` keyword; keep the existing cross-year error for the default.
- `src/eetools/utils.py:61 get_season_window`: start date moves to `year - 1` when `start_month > end_month` (Python-side branch; months are ints).
- `src/eetools/compositing.py:587` `build_seasonal_composites`: pass `allow_cross_year=True`; window, filtering, labels and QA layers already flow through `get_season_window` and `_composite`.
- `src/eetools/compositing.py:255 _jan1` / `_obs_gap`: unchanged; already count from the window start's year.
- `tests/test_season_months.py`: extend the parametrised validator tests.
- `tests/test_compositing.py:423 masked_triplet`, `:439 _value_at`: pattern for the synthetic `ee` test.
- `tests/test_sentinel1_timescan.py:78`: already asserts S1 rejects `(5, 3)`; keeps covering "default still rejects".

## Tasks
### 1. utils: cross-year validator option and window
- Files: `src/eetools/utils.py`, `tests/test_season_months.py`
- Test first: `validate_season_months((12, 2), allow_cross_year=True) == (12, 2)`; `(11, 1)` default still raises; `allow_cross_year=True` still rejects out-of-range/whole-month errors. `get_season_window(2020, 12, 2)` calls `ee.Date.fromYMD(2019, 12, 1)` and `fromYMD(2020, 2, 1)` (patch `eetools.utils.ee.Date`, no EE session); in-year `(3, 5)` uses the same year for both.
- Verify: `factory-check --quick` + `uv run pytest -q tests/test_season_months.py tests/test_sentinel1_timescan.py`
- Est: ~8 src lines

### 2. build_seasonal_composites opts in
- Files: `src/eetools/compositing.py`, `src/eetools/workflows.py` (docstring only), `tests/test_compositing.py`, `tests/test_workflows.py`, `CHANGELOG.md`
- Test first: synthetic `ee` test: images on 2019-11-15, 2019-12-15, 2020-02-15, 2020-03-15 with values 1, 2, 4, 8; `(12, 2)`, years 2020–2020, `composite_stat="mean"` → one image, value 3, `year=2020`, `season_months="12-2"`, `system:time_start` = 2019-12-01. Pure test: `build_seasonal_composites` with a mocked collection no longer raises on `(12, 2)` (mock `ee` as other pure compositing tests do), or the workflow rejection test switched to `(0, 4)`.
- Verify: `factory-check --quick` + `uv run pytest -q -m "not ee" tests/test_compositing.py tests/test_workflows.py`
- Est: ~2 src lines + docstrings

## Risks / open points
- The synthetic `ee` test needs the user's yes to run (negligible EECU).
- Researcher subagent skipped: the reuse map above came from reading the three call sites directly.
