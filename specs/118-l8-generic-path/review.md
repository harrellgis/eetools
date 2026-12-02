# Review: #118 Landsat 8 on the generic path

Sources: `codex review --base main` (no findings), `simplifier` subagent, `factory-check` (full: PASS, no bloat warnings).

| # | Source | Finding | Confidence | Decision | Outcome |
|---|---|---|---|---|---|
| 1 | simplifier | empty "Landsat 8 masking and preprocessing" banner in tests | medium | act | Removed with #2. |
| 2 | simplifier | per-test `ee` marks (+14 lines) to fit pure tests into `test_landsat.py`; a separate pure module is smaller | medium | act | Delegation tests moved to `tests/test_landsat_delegation.py`; `test_landsat.py` restored to main. |
| 3 | simplifier | `validate_l8_sr_date_range` (and `get_l8_sr_cld_col`) now have no internal callers | medium | skip | Public API; removing needs a deprecation decision, out of scope. Reported as a follow-up. |
| 4 | simplifier | `get_landsat_sr_collection` docstring still says l5/l7/l9 | high | act | Now l5/l7/l8/l9. |
| 5 | simplifier | positional-in / keyword-out assert is correct | info | skip-silent | — |
| 6 | factory-check | `get_landsat_sr_collection` docstring prose 5 lines (in scope after #4) | high | act | Trimmed to summary + 2 lines, same facts. |

Graph identity (plan acceptance): serialized EE graphs of `process_l8_image`, `build_cloudfree_l8sr_col` and `get_l8_sr_collection` (water mask on and off) hash identically on main and on this branch; each run imported its own source. Init only, no compute.
Test sensitivity: the 3 delegation tests fail against main's code and pass with the change.
