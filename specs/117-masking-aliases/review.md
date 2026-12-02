# Review: #117 masking aliases

Sources: `codex review --base main`, `simplifier` subagent, `factory-check` (full: PASS, no bloat warnings).

| # | Source | Finding | Confidence | Decision | Outcome |
|---|---|---|---|---|---|
| 1 | codex | `partial(build_non_water_mask, nir_band=...)` breaks positional thresholds: `build_l8_non_water_mask(col, 0.3)` raises TypeError (same for S2, HLS). | high (concrete repro) | act | The three builders are thin wrappers again, with their original signatures (first param `l8_/s2_/hls_collection` kept, so no rename). The NIR band comes from `*_BAND_MAP["nir"]`. The test now calls each builder positionally through a monkeypatched shared function. CHANGELOG rename note dropped. Deviates from the plan's partial; the issue's goal (same names, existing calls keep working) wins. |
| 2 | simplifier | landsat-only assert repeated in a parametrised test | medium | act | Split into `test_landsat_non_water_mask_is_shared`. |
| 3 | simplifier | test module docstring still says "via delegation" | medium | act | Reworded. |
| 4 | simplifier | partials lose per-sensor docstrings | high | skip | Moot after #1: the wrappers have docstrings. |
| 5 | simplifier | budget ~30 added vs ~63 actual (excl. plan) | medium | skip | Wrappers restored per #1; net change is still ~-130 lines. |

Test sensitivity: against the partial version, the 3 parametrised cases fail (TypeError); against the original pre-#117 code they failed on the identity asserts. Synthetic `ee` tests (test_masking, test_landsat, test_sentinel, test_hls; user-approved EECU): 44 passed after each round.
