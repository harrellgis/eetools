# Review: #127 docstrings, core modules

Sources: the `simplifier` subagent (fact-retention focus) and full `factory-check` (PASS). **`codex review` was not run** because Codex hit its usage limit mid-branch. Task 2 was Claude-built under the fallback path.

Gates: `docstring_check.py` on the 8 in-scope files gives no output (45 findings before); `docstring_only.py main` exits 0.

| # | Finding | Sev | Decision | Outcome |
|---|---|---|---|---|
| 1 | `export_composites_per_site` `nodata`: lost "stored (post-scaling) value" | med | act | Restored. |
| 2 | `unscaled_bands` (two functions): default patterns no longer named | med | act | Names the `clear_count`, `obs_doy_*` and `obs_gap*` patterns. |
| 3 | manifest affine lost "not GDAL order" | med | act | Restored. Kept on `crs`, the parameter that sets the affine. |
| 4 | `manifest_params_hash`: lost "same parameters, same hash"; Returns was advice | med | act | Returns describes the value and its determinism. |
| 5 | `get_date_window` Returns garbled (no tuple, exclusive end unclear) | med | act | "(start, end) as ee.Date … 1st of end_month (exclusive)", checked against the code. |
| 6 | `build_period_stack`: gap first-day rule lost; clear_count 0 | low-med | act | Gap rule restored. clear_count 0 is already on `add_clear_count`. |
| 7 | `export_image_to_gcs`: unmask mechanism dropped | low-med | skip | The `nodata` Arg keeps the caller-relevant fact (the fringe is filled with nodata). |
| 8 | `run_baseline_assessment` doesn't say rasters go to Drive as GeoTIFFs | low | skip | Covered by `export_folder` and the Returns side effect. |
| 9 | "Cross-year seasons are not supported" dropped | low | act | Restored in both seasonal docstrings. |
| 10 | `reduce_image_over_region`: no-size-check fact implicit | low | act | Now says so. |
| 11-15 | Returns without type names, awkward wording, module blank line, private one-liner, name-only Args | low/info | skip | Annotations carry the types; nothing wrong; checker clean. |

Dropped rationale is logged in `dropped.md`.
