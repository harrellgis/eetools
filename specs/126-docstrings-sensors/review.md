# Review: #126 docstrings, sensors/

Sources: `codex review --base main`, the `simplifier` subagent (fact retention, claims checked against code) and full `factory-check`.

Gates: `docstring_check.py` on all of `src/eetools/sensors/` gives no output (59 before); `docstring_only.py main` exits 0.

| # | Source | Finding | Sev | Decision | Outcome |
|---|---|---|---|---|---|
| 1 | codex | `woody_frac_h*` denominator lost (it's a share of the *valid* CHM area; `chm_valid_frac` is a share of the whole pixel) | P2 | act | Restored in Returns. Checked against the code (`gte` keeps the CHM mask; the valid fraction is the mean of an unmasked mask). |
| 2 | simplifier | "never difference a CHM against another epoch or product" lost (get_canopy_height, woody_fraction_from_chm) | med | act | Restored in both. |
| 3 | simplifier | `add_texture_to_collection`: "never on scene-level collections" lost | med | act | Restored in the summary. |
| 4 | simplifier | `calc_texture`: pin_scale EECU cost, "not a single reflectance band", and mask examples weakened | low-med | act | All three restored. |
| 5 | simplifier | S1 `VV_median_VH_median_db` formula and unit lost | low | act | "VV_median / VH_median, dB". |
| 6 | simplifier | DEM pinning reason lost | low | act | Returns says it's pinned so slope and aspect run at 30 m. |
| 7 | simplifier | `get_esa_cci_agb_change`: `agb_change` provenance unclear | low | act | "later minus earlier main AGB map; SD and QF from ESA_CCI_AGB_DIFF". |
| 8 | simplifier | VECEA licence note, glcm_radius worked example, DSWx catalogue-bug note | low | skip | Logged in dropped.md; the rules themselves survive. |
| 9 | factory-check | R0801 duplication `constants.py:78-90` / `:157-168` vs `indices.py:1218-1230` | high | skip | Pre-existing index-name lists, untouched (the diff in indices.py is docstrings only). It fires because indices.py is in the changed set. |
