# Review: golden pure test for the site-selection workflows (#113)

Sources: codex review · simplifier · factory-check bloat · Claude verification (mutation checks)

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 0a | Claude | test (task 1 v1) | Only 3 ranked / 7-cell pool; ladder never widened; 0 cells met mandatory SOP criteria (fallback path only) | high | act | task 1 redone: n=5, T1-2 strict rung, mixed mandatory_met, spanning case |
| 0b | Claude | test (task 2 v1) | NDVI and NDMI both linear in one per-cell value: swapping perf_deficit/moist_deficit weights left all scores identical | high | act | NDMI given an independent pattern; swap now fails the degraded test |
| 1 | codex review | – | No actionable defects | – | – | – |
| 2 | simplifier | test:11-16 | Constants path derived from SS; "one constant on copy" claim fragile | med | act | separate `CONSTANTS` and `SS` constants with a one-line comment |
| 3 | simplifier | test:15 | Module name `types` shadows stdlib | low | act | renamed `ss_types` |
| 4 | simplifier | test:256,347 | `value_counts(dropna=False)` with a `None` key is pandas-version-sensitive | med | act | `_gate_counts` helper: eligible = `isna().sum()` + non-null counts |
| 5 | simplifier | test:44-53 | Trivial docstrings on the two stub helpers | low | act | removed |
| 6 | factory-check | test:48 | ARG002 unused `key` in the `check_key` override | high | act | renamed `_key` (callers pass it positionally) |
| 7 | simplifier | test:269-286 | Patch could silently stop applying after a refactor | low | skip | already guarded: `dw_crops_focal == 0.6` only holds if the `reduce_dw_context` stub runs; an unpatched `reduce_focal_anchor_state` raises (EE not initialised) |
| 8 | simplifier | test:339-345 | Label columns more brittle than IDs/scores | low | skip | intentional: the port must preserve these outputs exactly |
| 9 | simplifier | test | Magic totals and hash constants (17, 997, …) | low | skip-silent | synthetic spread values; pinned totals are the golden record |
| 10 | simplifier | test | `_band_values` degraded overrides; no direct assert that `_run` ran | low | skip-silent | reviewer marked optional; `rung_reached` / params prove the path |

Mutation checks (by hand, reverted): `ReferenceWeights.natural_persist` 0.25→0.30 fails both reference cases; swapping `DegradedWeights.perf_deficit`/`moist_deficit` fails the degraded case.
Rounds: 1/2 · Final factory-check: `RESULT: PASS` (619 offline tests)
Unresolved: none
