# Review triage: #67 cross-year seasons

Sources: `codex review --base main` (no findings), `simplifier` subagent, `factory-check --snapshots` (PASS, no bloat WARNs, no snapshot diffs).

| # | Source | file:line | Finding | Confidence | Decision | Reason / fix |
|---|---|---|---|---|---|---|
| 1 | simplifier | src/eetools/utils.py:169 | Default-path error text still says "split a cross-year window" | low | skip | Still correct for S1 timescan and PALSAR, which keep rejecting |
| 2 | simplifier | src/eetools/utils.py:75 | `ee.Number` arm of the year shift untested | med (tests) | act | `build_seasonal_composites` passes `ee.Number`, so the arm is needed; added `test_get_season_window_shifts_server_side_year` |
| 3 | simplifier | tests/test_workflows.py:808 | Rejection tests moved to `(0, 4)` as the spec asks | low | skip | No change requested |
| 4 | simplifier | tests/test_season_months.py:12 | bool→options dict indirection | med | act | Parametrise kwargs directly |
| 5 | simplifier | tests/test_compositing.py:~478 | Property check plumbing (`Dictionary.fromLists`, datetime) | low | skip-silent | Correct; one `getInfo` for three properties |
| 6 | simplifier | spec | `doy` behaviour documented, not tested | low | skip | Spec asks only to document; zero code change there |
| 7 | simplifier | src/eetools/workflows.py:601 | Docstring trim dropped "wider date range is safe" | low | skip | Trim on edit per AGENTS.md; `start_date`/`end_date` lines now say the needed range |

## Test sensitivity
`sensitivity.py --base main -- uv run pytest -q -m "not ee" tests/test_season_months.py tests/test_compositing.py tests/test_workflows.py tests/test_sentinel1_timescan.py` → SENSITIVE.

## Not verified
- Synthetic `ee` test `test_build_seasonal_composites_cross_year_mean` not run (live EE needs the user's yes).
- Real-data check: n/a (AGENTS.md names no `## Real data`).
