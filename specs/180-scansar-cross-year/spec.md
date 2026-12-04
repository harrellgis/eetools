# Spec: Cross-year seasons in palsar2_scansar_composite (#180)

## Goal
`palsar2_scansar_composite` rejects seasons whose start month follows the end month, such as `(12, 2)`, so tgbs_rs skips the HV structure band for projects with a cross-year dry window. Accept them with the #67 convention: label by the end month's year, `system:time_start` at the window start.

## Scope
- In:
  - `sensors/palsar/preprocessing.py::palsar2_scansar_composite`: validate with `validate_season_months(months, allow_cross_year=True)`; select scenes with `filterDate(*get_season_window(year, m0, m1))` instead of the two `calendarRange` filters; set `system:time_start` to the window start's millis.
  - Its docstring (`months`, `year`, `system:time_start`, `Raises`) and the module docstring line if it says "in-year".
  - `CHANGELOG.md` `[Unreleased]` entry.
  - Tests: the `(10, 2)` case leaves `test_palsar2_scansar_composite_rejects_bad_args`; a pure test that `(12, 2)` is accepted; a synthetic `ee` test for a cross-year window.
- Out:
  - `get_palsar2_yearly`, `build_seasonal_s1_timescan` and other builders (still in-year only).
  - Release, version bump, tgbs_rs changes (see below).

## Behaviour
- `palsar2_scansar_composite(scenes, 2025, (12, 2))` composites scenes from 2024-12-01 up to (not including) 2025-03-01. Properties: `year=2025`, `start_month=12`, `end_month=2`, `system:time_start` = 2024-12-01. Bands, reducers, units and the empty-window behaviour are unchanged.
- In-year seasons give the same scenes as today: `filterDate(1 m0 of year, 1 of month after m1)` equals `calendarRange(year) ∩ calendarRange(m0, m1)` (both in UTC). `system:time_start` stays 1 `m0` of `year`.
- The caller's `collection` must cover from 1 `start_month` of `year - 1` for a cross-year season.
- Invalid months (out of 1–12, not a pair, non-integer) still raise `ValueError`.

## tgbs_rs impact (follow-up PR there, after release + repin)
The call `palsar2_scansar_composite(scenes, w.year, p.months, polarizations=SCANSAR_POLS)` in `jobs/structure.build_image` already passes the end-month year (`HvWindow.year` from `periods.season_bounds`), so it needs no change. tgbs_rs must:
1. `jobs/structure.hv_windows`: drop the `months[0] > months[1]` early `return []` and its comment; update the `Returns:` line. `season_bounds` already starts the window in `year - 1`.
2. `cli.py` (~l.1129): remove the `elif p.months[0] > p.months[1]` "no ScanSAR HV (dry window crosses the year …)" branch.
3. `docs/methods.md` l.355: drop "PALSAR-2 ScanSAR HV is skipped for a cross-year dry window"; say HV windows are labelled by the end month's year.
4. `tests/test_structure.py::test_cross_year_dry_window_skips_hv`: replace with a test that a `(12, 2)` dry window yields `HvWindow(2015, date(2014, 12, 1), …)` onward, `HV_<year>` band_meta rows with period `2014-12/2015-02`, and no "crosses the year" CLI note.
5. Check: the first window (year 2015) now starts 2014-12-01; the scene request starts there, so it must lie inside the ScanSAR L2.2 record (`get_palsar2_scansar` validates live). If it doesn't, raise `SCANSAR_FIRST_YEAR` to 2016 for cross-year windows or clamp `start`.

## Acceptance criteria
- [ ] `palsar2_scansar_composite("COL", 2025, (12, 2))` does not raise (ee mocked) → pure test in `tests/test_palsar.py`
- [ ] Bad pairs `(0, 5)`, `(6, 13)` still raise → existing parametrized test
- [ ] Synthetic scenes on 2024-11-15, 2024-12-15, 2025-02-15, 2025-03-15, 2025-12-15 → `(12, 2)` with `year=2025` gives `n_scenes == 2`, `scene_count == 2`, `system:time_start` == 2024-12-01, `year == 2025` → new `ee` test in `tests/test_palsar.py`
- [ ] Existing synthetic in-year tests (`test_scansar_composite_window_and_count` etc.) still pass unchanged
- [ ] `uv run pytest -q -m "not ee"` passes; `factory-check` PASS
- [ ] Synthetic `ee` tests in `tests/test_palsar.py` pass (needs the user's yes; negligible EECU)
- [ ] CI green on the PR

## Decisions from the interview
- Label year → end month's year; `system:time_start` → window start (issue proposal, #67 convention).
- tgbs_rs removes the HV skip after the eetools release and repin (issue comment, 2026-12-04).
