# Review: #122 unreferenced public functions

| # | Source | Finding | Confidence | Decision | Reason / fix |
|---|---|---|---|---|---|
| 1 | codex review | The kNDVI migration recipe drops the source bands, and the temporal variant loses the `kNDVI_temp_est` name and the `crs`/`best_effort` options | medium (docs, data integrity) | act | CHANGELOG now shows the `addBands` form, sets `output_band`, and notes the missing options |
| 2 | codex review | The `get_l8_sr_cld_col` replacements add pixel masking; the removed function only filtered scenes | medium (data integrity) | act | CHANGELOG gives the filter-only chain and lists `build_cloudfree_landsat_col` as the masked alternative |
| 3 | factory-check | R0801: index list duplicated between `constants.py` and `indices.py` | high | skip | Pre-existing (the deletions only shifted line numbers); tracked by #69 |
| 4 | simplifier | `maxPixels=4096` assertion pins a constant | low | skip-silent | Intended: the test should fail when the key call changes |
| 5 | simplifier | More lines removed than estimated (297 vs about 200) | low | skip-silent | Estimate only |

## Sensitivity
Each kept function had one change made to it (mangrove band name, the TerraClimate map callable, the resample method). All three tests failed; after `git checkout -- src` all three passed.
