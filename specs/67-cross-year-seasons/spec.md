# Spec: Cross-year seasons in build_seasonal_composites (#67)

## Goal
`build_seasonal_composites` rejects seasons whose start month is after the end month, such as a December–February dry window `(12, 2)`. tgbs_rs gates cross-year dry windows on this. Accept them, labelled by the end month's year.

## Scope
- In:
  - `utils.validate_season_months` gains a keyword `allow_cross_year: bool = False`. Default behaviour is unchanged (still raises), so `build_seasonal_s1_timescan` and the PALSAR seasonal builder keep rejecting cross-year pairs.
  - `utils.get_season_window(year, start, end)`: when `start > end`, the window starts on 1 `start` month of `year - 1` and ends (exclusive) on 1 of the month after `end` in `year`. In-year windows are unchanged.
  - `build_seasonal_composites` validates with `allow_cross_year=True`. `run_seasonal_site_timeseries` passes `season_months` straight through, so it gets the feature too; only its docstring changes.
  - Docstrings of the touched functions; `CHANGELOG.md` `[Unreleased]` entry.
  - Pure tests for the validator and window; a synthetic `ee` test for a cross-year composite; update `test_run_seasonal_site_timeseries_rejects_bad_season_months` (its `(8, 3)` becomes valid; use an out-of-range pair instead).
- Out:
  - Cross-year support in `build_seasonal_s1_timescan`, PALSAR, `get_date_window`, `build_period_*`.
  - Release, version bump, the tgbs_rs flag flip.

## Behaviour
- `build_seasonal_composites(col, ["NDVI"], 2019, 2021, (12, 2), "dry")` → three composites: Dec 2018–Feb 2019 (`year=2019`), Dec 2019–Feb 2020 (`year=2020`), Dec 2020–Feb 2021 (`year=2021`). `season_months="12-2"`. Years with no imagery in the window are omitted, as today.
- `system:time_start` = window start (1 Dec of the previous year), as today for in-year seasons.
- `start_year`/`end_year` name label years, so the collection must cover from 1 Dec of `start_year - 1`.
- QA `doy` layer: days counted from 1 January of the window's start year (current `_jan1` behaviour), so February in a Dec–Feb season reads 397–425, not 32–59. `gap` is unaffected.
- `(m, m)` stays a one-month in-year season. `(1, 12)` stays the full year.

## Acceptance criteria
- [ ] `validate_season_months((12, 2), allow_cross_year=True) == (12, 2)`; default still raises → `tests/test_season_months.py`
- [ ] `get_season_window(2020, 12, 2)` spans 2019-12-01 to 2020-03-01 → pure test with a mocked/inspected `ee.Date` or synthetic `ee` test
- [ ] Cross-year composite: synthetic images in Nov 2019, Dec 2019, Feb 2020, Mar 2020 → `(12, 2)` with year 2020 averages only Dec and Feb, `year=2020`, `season_months="12-2"` → synthetic `ee` test in `tests/test_compositing.py`
- [ ] `build_seasonal_s1_timescan` still rejects `(12, 2)` → existing/pure test
- [ ] `uv run pytest -q -m "not ee"` passes; `factory-check` PASS
- [ ] Synthetic `ee` tests for the new cases pass (needs the user's yes; negligible EECU)
- [ ] CI green on the PR

## Decisions from the interview
Approved 2026-12-04, all four recommendations:
- Mechanism → `allow_cross_year=False` keyword on `validate_season_months`; `get_season_window` handles start > end; only `build_seasonal_composites` opts in.
- `system:time_start` → window start (1 Dec of the previous year); `year` carries the label.
- QA `doy` → counted from 1 Jan of the window's start year (Feb reads 397–425), documented.
- `run_seasonal_site_timeseries` → docstring updated; its `(8, 3)` rejection test switches to an out-of-range pair.
