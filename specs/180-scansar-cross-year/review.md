# Review: Cross-year seasons in palsar2_scansar_composite (#180)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex review | — | No findings. Its sandbox couldn't run tests (no temp dir); ignored | — | — | — |
| 2 | simplifier | src/eetools/sensors/palsar/preprocessing.py:229-245 | Docstring trim dropped true facts (seam double count, first-scene projection, `collection` unit source) | med | act | restored concisely; trimming the rest follows AGENTS.md ("trim when next edited") · `review: restore docstring facts` |
| 3 | simplifier | src/eetools/sensors/palsar/preprocessing.py:232 | `collection` doesn't say a cross-year window needs scenes from `year - 1` | low | act | wording added, same commit |
| 4 | simplifier | module docstring | Might still say "in-year" | low | skip | `rg "in-year" src/eetools/sensors/palsar/` finds nothing |
| 5 | simplifier | tests/test_palsar.py:139 | Pure test asserts via mocks; a bit heavy | low | skip-silent | correct |
| 6 | factory-check bloat | — | No WARN lines | — | — | — |

Sensitivity: `sensitivity.py --base main -- uv run pytest -q -m "not ee" tests/test_palsar.py` → SENSITIVE.
Real-data check: n/a (AGENTS.md names no `## Real data`; synthetic `ee` tier awaits the user's yes).

Rounds: 1/2 · Final factory-check: RESULT: PASS (snapshots: none changed)
Unresolved: synthetic `ee` tests (`test_scansar_composite_cross_year_window` and the existing in-year ScanSAR tests) not run, awaiting approval.
