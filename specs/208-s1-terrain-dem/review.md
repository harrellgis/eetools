# Review: normalize_terrain — sensor azimuth from platformHeading, optional custom DEM (#208)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex review | — | no actionable defects | — | — | — |
| 2 | simplifier | preprocessing.py:101 | comment says the re-attach is for the footprint; it is now needed for `platformHeading` (speckle filter keeps only `system:time_start`) | med | act | review: docstring and comment |
| 3 | simplifier | terrain.py:34 | `_sensor_azimuth` single caller | low | skip | tested directly by the spec's azimuth criterion |
| 4 | simplifier | constants.py:477 | `S1_HEADING_PROPERTY` uncommented | low | skip-silent | |
| 5 | simplifier | tests:~120 | hard-coded outside point | low | skip | 36.81° E is ~1.1 km east of the fixture point (36.8° E), outside the ±100 m plane box |
| 6 | factory-check | terrain.py:41-53 | `normalize_terrain` prose 4 lines (max 3) | high | act | warnings from #204 kept, shortened to 2 lines |

Sensitivity: `sensitivity.py --base main -- uv run pytest -q -p no:cacheprovider -m "not ee" tests/test_sentinel1_terrain.py` → SENSITIVE.
Live EE (`ee` synthetic + `slow` Innsbruck): not run yet, needs the user's yes.

Rounds: 1/2 · Final factory-check: RESULT: PASS
Unresolved: live EE tests
