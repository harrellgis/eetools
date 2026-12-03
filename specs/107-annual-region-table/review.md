# Review: annual_region_table: one helper for per-year region tables (#107)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | factory-check | src/eetools/zonal.py:305 | PLR0913: 9 arguments | high | skip | Signature fixed by the user's decision on the issue (6 are keyword-only) |
| 2 | codex | src/eetools/zonal.py:341 | `id_property` equal to the reducer output name (e.g. "mean") gets overwritten by the statistic | med | skip | Speculative edge case not in the spec; same behaviour as the old firms/gedi code |
| 3 | codex | src/eetools/zonal.py:349 | `value_name` of "year"/"region_id" overwrites a required column | med | skip | Speculative caller error, not in the spec; no validation added |
| 4 | codex | src/eetools/zonal.py:324 | Docstring says single-output; a multi-input reducer (`toList(2)`) also fails | med | act | Docstring now says single-input, single-output (review commit) |
| 5 | simplifier | tests/test_firms.py:76, tests/test_gedi.py:72 | `kwargs["reducer"] is reducer` repeats the dict-equality assert | high | act | review commit |
| 6 | simplifier | tests/test_gedi.py:77-85 | Test re-implements the mapped lambda (select/rename) beyond the spec | med | act | Trimmed to filterDate, unmask, setDefaultProjection, helper kwargs (review commit) |
| 7 | simplifier | tests/test_zonal.py:136 | `getOutputs.assert_not_called()` covered by `mock_ee.mock_calls == []` | low | skip | `reducer` is a separate Mock, so `mock_ee.mock_calls == []` does not cover it |
| 8 | simplifier | tests/test_firms.py, tests/test_gedi.py | Per-year unmask/rename call-list asserts duplicate filterDate coverage | low | skip-silent | |
| 9 | simplifier | tests/test_zonal.py:99-102 | Asserts pin how the output name is read | low | skip | The no-getInfo, server-side output-name read is a spec decision worth pinning |
| 10 | simplifier | tests/test_zonal.py:137 | `ee` test uses mean, AC says sums | low | skip | Mean exercises the generic output-name path; values hand-computed either way |

Tests sensitivity: `sensitivity.py --base main -- pytest -m "not ee" tests/test_zonal.py tests/test_firms.py tests/test_gedi.py` → SENSITIVE.
Live EE (user-approved, synthetic only): `EE_PROJECT=charrell-personal pytest -m "ee and not slow" tests/test_zonal.py tests/test_firms.py tests/test_gedi.py` → 22 passed.
Real-data check: AGENTS.md names no `## Real data`; `slow` tests not run (no approval for real datasets).

Rounds: 1/2 · Final factory-check --snapshots: `RESULT: PASS with warnings` (only PLR0913, justified in #1)
Unresolved: none
