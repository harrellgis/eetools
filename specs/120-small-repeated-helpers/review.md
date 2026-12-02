# Review: #120 small repeated helpers

Sources: `codex review --base main`, `simplifier` subagent, full `factory-check`.

| # | Source | Finding | Confidence | Decision | Outcome |
|---|---|---|---|---|---|
| 1 | codex | NBAR NDMI/NBR via `calc_ndmi`/`calc_nbr` changes the graph; the plan's parity bullet listed NBAR | high | act | Reverted to hand arithmetic. normalizedDifference returns 0 at 0/0 (the arithmetic masks) and masks negatives. The graph is identical to main again. Recorded under Deviations. |
| 2 | simplifier | nothing pure checks the single-`getInfo` claim | medium (tests) | act | `test_validate_collection_date_range_makes_one_getinfo`. It fails on main's utils.py and passes here. |
| 3 | simplifier | `_utc_datetime` has one caller and `_utc_day` wraps it | medium | act | Folded into `_utc_day`; years read from its ISO string. |
| 4 | simplifier | `calc_embi` docstring garbled the ASI line and moved the rationale into Returns | medium | act | Restored the green/SWIR1 MNDWI and normalizedDifference rationale as prose; Returns describes the value. |
| 5 | simplifier | plan file lists omit the changed mock tests | medium | act | Recorded under Deviations. |
| 6 | simplifier | parametrized date tests branch on input | low | skip-silent | Correct as written. |
| 7 | simplifier | one-line docstrings on private helpers (`_agb_year`, `_mcd12q2_year`) | low | skip | One-liners are allowed for private functions. The narrating NBAR `_process` docstring went with #1. |
| 8 | simplifier | trimmed public docstrings carry facts in two-line Args entries / long Returns | low | skip | Facts kept, and the docstring bloat check passes. |
| 9 | factory-check | R0801 duplication `constants.py:78-90` / `:157-168` vs `indices.py:1259-1271` | high | skip | Pre-existing. This branch changes only `indices.py:816-838` (calc_embi); the warning fires because indices.py is in the changed set. |

Graph identity (init only, no compute): byte-identical to main for get_forest_loss_image (clipped and unclipped), get_forest_loss_year_image, get_forest_loss_in_period, get_tree_cover_mask, overwrite_fpar_band, get_modis_nbar_collection, _mcd12q2_year, ESA CCI _agb_year, get_echosat_collection and get_palsar2_yearly. `calc_embi` changes by design; its value is pinned by `test_calc_embi_value`, which passes on main and here.
Plots: the Agg-rendered raw pixels of all four functions are identical to main.
Synthetic `ee` tests (user-approved EECU): 254 passed after task 2. A zsh glob miss ran the whole `ee and not slow` suite rather than the touched files; it was still synthetic only, with slow and real-dataset tests excluded. After task 3, 19 passed in test_utils; after the review fixes, 68 passed in test_utils, test_indices and test_modis.
Test sensitivity: `test_year_helpers` errors without `validate_year_order`; the one-getInfo test fails on main.
