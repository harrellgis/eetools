# Review: SMA endmember sensitivity check and out-of-range diagnosis (#191)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex | src/eetools/sma.py:225 | Duplicate band names silently overwrite `resid_<band>` keys | med | act | data integrity; `ValueError` on non-unique bands + test · f676552 |
| 2 | codex | spec.md:36 | Spec claims residual sign shows bands the simplex can't reach; it's a joint-fit trade-off | med | act | wording corrected; docstring never claimed it · 3984395 |
| 3 | factory-check | src/eetools/sma.py:157 | PLR0913: `endmember_sensitivity` has 6 args | high | skip | pixels, sets + `baseline` and the three `qa_row` QA kwargs, all keyword-only; mirrors `qa_row`'s own 6-arg signature, and tgbs_rs#71 passes its `EndmemberQA` fields straight through |
| 4 | simplifier | src/eetools/sma.py:199 | Baseline `mad_* = 0.0` branch is redundant | med | skip | needed: baseline NDFI/GV_shade can be NaN (all-shade pixel), spec fixes baseline MAD at 0 |
| 5 | simplifier | src/eetools/sma.py:106 | `_nanmean` check clumsy | med | act | `np.isnan(values).all()` · f676552 |
| 6 | simplifier | src/eetools/sma.py:236 | Row building in `out_of_range` wordy | low | act | single dict literal, −8 lines · f676552 |
| 7 | simplifier | src/eetools/sma.py:200 | Baseline output reuse micro-optimisation | low | skip-silent | |
| 8 | simplifier | src/eetools/sma.py:197 | `if metric == "RMS": continue` verbose | low | skip-silent | correct and explicit |
| 9 | simplifier | tests | No test for NaN pixels / duplicate set names | low | skip | not in spec (dict keys can't duplicate) |

Test sensitivity: `sensitivity.py --base main -- pytest tests/test_sma.py -k "sensitivity or out_of_range"` → SENSITIVE.
Real-data check: none. AGENTS.md names no `## Real data`; the functions are pure numpy, no EE.
Budget: planned ~70, actual 93 lines added under `src/` (two public docstrings + `_nanmean` helper for warning-free empty input).

Rounds: 1/2 · Final factory-check: `RESULT: PASS with warnings (fix each, or justify it in review.md)` (only #3, justified)
Unresolved: none
