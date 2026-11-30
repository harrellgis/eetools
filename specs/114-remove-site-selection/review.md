# Review: remove site_selection from eetools (#114, task 1)

Sources: codex review · simplifier · factory-check · Claude verification

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 0 | Claude | – | Every `eetools` name tgbs_rs imports still resolves; tests 954 → 741 (213 ported) | – | – | verified |
| 1 | codex review | – | Removals match the migration; no remaining imports of removed APIs in either repo | – | – | no findings |
| 2 | simplifier | constants.py:1257-1278 | "Shared" block kept 8 constants used nowhere in either repo (`DEFAULT_TIER_DISTANCES_KM`, `DEFAULT_SCREEN_CELL_M`, `SOP_*_TOL_*`, `CLIMATE_PREDICTORS`, `TERRAIN_SOIL_PREDICTORS`, `LANDUSE_MIN_NATURAL_PERSIST` (stale 0.8), `LANDUSE_CLASSES`) | med | act | deleted; header now "Coast distance"; CHANGELOG mentions them |
| 3 | simplifier | constants.py:967 | Header "CHIRPS v3 PENTAD (site selection, P1)" | high | act | renamed "CHIRPS v3 PENTAD" (constants stay: sensors/chirps uses them) |
| 4 | simplifier | constants.py:1080-1203 | VECEA class tables may be tgbs_rs-only | low | skip | `sensors/vecea/preprocessing.py` uses all three |
| 5 | simplifier | moved_constants.txt | Not in the plan's file list | low | skip | spec artifact: the exact list of the 99 deleted names |
| 6 | factory-check | constants.py | duplication warning | low | skip | pre-existing duplicate blocks in unchanged constants |

Rounds: 1/2 · Final factory-check: `RESULT: PASS with bloat warnings` (row 6) · Unresolved: none
