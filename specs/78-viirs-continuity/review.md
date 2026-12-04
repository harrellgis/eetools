# Review: VIIRS continuity for MODIS fire and phenology (#78)

Sources: codex review · simplifier · factory-check bloat (no WARN lines)

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex P2 | src/eetools/sensors/viirs/preprocessing.py:135 | Date validator rejects a full-year request when the newest monthly image is 1 December | med | skip | Pre-existing in the shared `validate_collection_date_range`; `get_modis_burned_area_collection` behaves identically. Changing a shared util is outside #78. Flagged in the report. |
| 2 | codex P3 | tests/test_viirs.py:302 | The 30-day MODIS comparison can't resolve a ±1-day epoch error | med | skip | No independently dated VNP22Q2 observation exists to check against. The test catches gross epoch errors (wrong origin year, 1970 vs 2000). ±1 day is recorded as residual uncertainty. |
| 3 | simplifier 1 | src/eetools/sensors/viirs/preprocessing.py | Synthesised NumCycles | med | skip | User decision 1a (2026-12-04): derive it, capped at 2. |
| 4 | simplifier 2 | src/eetools/constants.py:1379 | `FIRMS_NOAA20_NATIVE_SCALE_M` unreferenced | high | act | Named in the `firms_counts` scale docstring, beside `FIRMS_NATIVE_SCALE_M` (review commit). |
| 5 | simplifier 3 | src/eetools/sensors/firms/preprocessing.py:75 | Replace the if/elif with a sources dict | low | skip | Two sources; a dict adds indirection. The None default is needed because defaults differ per source. |
| 6 | simplifier 4 | src/eetools/sensors/viirs/preprocessing.py:30 | Helper branches | low | skip-silent | |
| 7 | simplifier 5 | src/eetools/constants.py:1433 | NumCycles-only constants | low | skip | Tied to #3. |
| 8 | simplifier 6 | src/eetools/sensors/viirs/preprocessing.py | Empty-bands check not in spec | low | skip | Mirrors `get_mcd12q2`; both checks are tested. |
| 9 | simplifier 7 | src/eetools/sensors/firms/preprocessing.py | Rewritten docstrings dropped MODIS usage notes | med | act | Restored the masked-where-no-detection, unweighted-sum and buffer-small-regions notes (review commit). |
| 10 | simplifier | — | src budget ~200 net vs planned 110 | — | note | Mostly docstrings, imports and the constants block. No speculative code found. |

Sensitivity: `sensitivity.py --base main -- uv run pytest -q -m "not ee" tests/test_viirs.py tests/test_firms.py tests/test_modis.py` → SENSITIVE.
Real-data check: needs live EE (questions.md).

Live run 1 (036f6d1): 18 passed, 1 failed (`test_get_vnp22q2_real`, Kenya mean Δ 34 days). Diagnosed as a VNP22Q2 decoding error: the guide's offset is 366·(year − 2000); fixed in 7b8f0b1. The slow test is now Iowa, paired median ≤ 7 days. Row 2 is moot: the epoch is now documented, not inferred.

Merged origin/main (b3318eb; CHANGELOG conflict resolved, all entries kept). `factory-check --snapshots` passes only with `env -u PROJ_DATA`: with PROJ_DATA set, main's `tests/test_local.py::test_pixel_area_geotiff` fails with a rasterio CRS error (local environment, not this branch).

Rounds: 2/2 · Final factory-check: RESULT: PASS (`env -u PROJ_DATA factory-check --snapshots`)
Unresolved: live re-run of the 7 #78 EE tests (awaiting approval).
