# Review: GLAD GLCLU2020 forest height 2000/2020 (#77)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex review | — | No actionable defects | — | — | — |
| 2 | simplifier | src/eetools/constants.py:425-426 | `GLAD_FOREST_HEIGHT_BANDS` / `_CHANGE_BAND` used once; indirection | med | act | band names are output names, not catalogue facts; literals in the function (`review: inline GLAD band names`) |
| 3 | simplifier | src/eetools/sensors/canopy_height/preprocessing.py:225-231 | `zip` loop + unpack longer than two direct selects | med | act | same commit |
| 4 | simplifier | preprocessing.py:232 | trailing `.toInt16()` may be redundant | low | skip | explicit cast guarantees the spec'd int16 regardless of EE's type promotion; the `ee` test checks the type |
| 5 | simplifier | preprocessing.py:215-217 | docstring second line long | low | skip-silent | matches sibling ETH/GLAD 2019 docstrings; docstring bloat check PASS |
| 6 | simplifier | tests/test_canopy_height.py constants test | restates literals | low | skip | spec asks for it |
| 7 | simplifier | README.md, sensors.md | repeated wording | low | skip | spec asks for both |
| 8 | factory-check bloat | — | no WARN lines | — | — | — |

Sensitivity: `sensitivity.py --base main -- uv run pytest -q -m "not ee" tests/test_canopy_height.py` → SENSITIVE.
Not run: `ee` synthetic and `slow` real-point tests (live EE; orchestrator, with the user's yes).
Real-data check: AGENTS.md names no `## Real data`; the asset probe (user-approved, 2026-12-04) set the asset facts.

Rounds: 1/2 · Final factory-check: `RESULT: PASS` (gates, bloat, snapshots unchanged)
Unresolved: none
