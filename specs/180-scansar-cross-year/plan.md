# Plan: Cross-year seasons in palsar2_scansar_composite (#180)

Spec: `spec.md` · Budget: ~10 lines added under `src/` (tests and docs not counted)

## Reuse map
- `src/eetools/utils.py:61 get_season_window(year, start, end)`: returns `(start, end_exclusive)` `ee.Date`s; handles start > end by starting in `year - 1`. Use it for the filter and for `system:time_start`.
- `src/eetools/utils.py:145 validate_season_months(..., allow_cross_year=True)`: opt in.
- `src/eetools/compositing.py:586-600 build_seasonal_composites`: the #67 pattern to copy (validate with opt-in, `filterDate(window_start, window_end)`, `system:time_start = window_start.millis()`).
- `tests/test_palsar.py:124-137` (bad-args test), `:141 _scansar_scene`, `:235 test_scansar_composite_window_and_count`: patterns for the new tests.

## Tasks
### 1. Accept cross-year months in palsar2_scansar_composite
- Files: `src/eetools/sensors/palsar/preprocessing.py`, `tests/test_palsar.py`, `CHANGELOG.md`
- Reuse: `get_season_window`, `validate_season_months(allow_cross_year=True)`, #67 pattern.
- Test first:
  - Remove `({"months": (10, 2)}, "year end")` from the bad-args parametrize.
  - Pure `test_palsar2_scansar_composite_accepts_cross_year_months`: with `palsar.ee` and `palsar.get_season_window` patched (mock returning two mocks), `palsar2_scansar_composite("COL", 2025, (12, 2))` does not raise and `get_season_window` is called with `(2025, 12, 2)`.
  - `ee` `test_scansar_composite_cross_year_window`: scenes on 2024-11-15, 2024-12-15, 2025-02-15, 2025-03-15, 2025-12-15; `(12, 2)`, year 2025 → `n_scenes == 2`, `scene_count == 2`, `year == 2025`, `start_month == 12`, `end_month == 2`, `system:time_start` == 2024-12-01 millis.
- Code: validate with `allow_cross_year=True`; `window_start, window_end = get_season_window(year, m0, m1)`; replace the two `calendarRange` filters with `.filterDate(window_start, window_end)`; `system:time_start: window_start.millis()`. Update the docstring (`year` = end month's year; `months` may cross the year end, e.g. (12, 2); `system:time_start` = window start; `Raises` no longer mentions crossing the year end). CHANGELOG `[Unreleased]` → `### Added` entry citing #180.
- Verify: `factory-check --quick` + `uv run pytest -q -m "not ee" tests/test_palsar.py`
- Est: ~10 src lines

## Risks / open points
- `filterDate` vs `calendarRange`: same scenes for in-year seasons (both UTC); existing synthetic `ee` tests cover it. The `ee` tier needs the user's yes.
