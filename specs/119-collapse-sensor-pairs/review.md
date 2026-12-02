# Review: #119 collapse duplicated sensor pairs

Sources: `codex review --base main`, `simplifier` subagent, full `factory-check` (PASS, no bloat warnings).

| # | Source | Finding | Confidence | Decision | Outcome |
|---|---|---|---|---|---|
| 1 | codex | `validate_season_months` truncates with `int()`, so `(12, 12.9)` becomes December where main raised | high (concrete repro) | act | Rejects non-whole months ("must be whole months"). Test added. It fails without the fix. |
| 2 | codex + simplifier | HLS cloud-free builders and collection getters aren't fully collapsed | medium | skip | Deliberate. The leftover is a 2-3 line chain over public functions, and a single generic needs 7 args (PLR0913) or tuple packing. Recorded under Deviations in plan.md. |
| 3 | codex + simplifier | DSWx generic takes no label or validator; validation stays in each getter | medium | skip | Same reason as #2. Recorded in plan.md. |
| 4 | simplifier | pure season tests are in a new file, not `test_utils.py` | medium | act | Recorded in plan.md. `test_utils.py` is module-marked `ee`. |
| 5 | simplifier | no pure delegation tests guard the HLS/DSWx wrappers in CI | low | skip | The existing synthetic `ee` tests in test_hls/test_dswx exercise them (85 passed), and graph identity was checked. |
| 6 | simplifier | CHANGELOG doesn't mention `int()` coercion | low | skip | Moot after #1. |
| 7 | simplifier | `palsar2_scansar_composite` Returns line is long | medium | skip | It carries facts (scene_count semantics, seam double-count, projection pin) moved out of prose to meet the 3-line limit. One entry per field is kept. |
| 8-11 | simplifier | facts kept, re-export used, public API unchanged apart from the listed additions | info | skip-silent | — |

Graph identity (serialized EE graphs, init only, no compute): byte-identical to main after each task for every HLS L30/S30 public function, `get_hls_merged_collection` (two variants), both DSWx getters, `build_seasonal_composites` and `build_seasonal_s1_timescan`. PALSAR gains `copyProperties` nodes (values unchanged).
Synthetic `ee` tests (user-approved EECU): 85 passed across test_hls, test_dswx, test_sentinel1_timescan, test_compositing, test_palsar and test_utils.
Test sensitivity: the season tests fail against main's code (5 failed) and against the pre-fix validator (1 failed). The PALSAR `linear=True` test can't pass without the new keyword (TypeError).
