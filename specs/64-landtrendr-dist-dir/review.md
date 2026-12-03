# Review: LandTrendr: pass dist_dir through to the output parsers (#64)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex review | — | No actionable defects in propagation, fallback or loss/gain selection | — | — | — |
| 2 | simplifier | src/eetools/landtrendr/outputs.py:133-137 | `get_change_map` resolves `dist_dir` twice (second `If` graph) | med | skip | Resolving once means widening the public `get_segment_data` annotation to `ee.Number`; the extra node is two cheap server-side ops |
| 3 | simplifier | src/eetools/landtrendr/outputs.py:120 | Trimmed docstring dropped valid `sort` values and the "filters apply when checked" note | med | act | `review: restore get_change_map change_params detail` |
| 4 | simplifier | src/eetools/landtrendr/outputs.py:31-38 | Row-index mapping gone from `get_segment_data` docstring | low | skip | Returns line lists all 8 rows in order; nothing lost |
| 5 | simplifier | src/eetools/landtrendr/collection.py:205 vs :106 | `LANDTRENDR_DIST_DIR.get(...)` lookup in two places | low | skip | Allowed by the plan; one line each, no helper with one extra caller |
| 6 | simplifier | tests/test_landtrendr.py `test_resolve_dist_dir` | Asserts the exact call chain | low | skip | It is the offline sensitivity test (plan); behaviour is covered by the `ee` tests |
| 7 | simplifier | tests/test_landtrendr.py | Mixed typing style across new tests | low | skip-silent | style |
| 8 | factory-check | — | No bloat warnings | — | — | — |

Sensitivity: `sensitivity.py --base main -- uv run pytest -q tests/test_landtrendr.py -m "not ee"` → SENSITIVE.
Synthetic EE tier (`-m "ee and not slow" -k dist_dir`, run by the orchestrator with the user's yes): 10 passed.
Real-data check: none (no live compute on real data; `slow` tier not run).

Rounds: 1/2 · Final factory-check: RESULT: PASS
Unresolved: none
