# Plan: io.py and workflows.py small cleanups (#116)

Small path (chore). Budget: ~45 added / ~65 removed (code + tests).

**Goal:** remove dead and duplicated code in `io.py` and `workflows.py`. Behaviour stays the same, except for the `file_suffix` default the issue asks to drop.
**Acceptance:**
- `export_image_collection_to_drive` builds its suffix with `_image_export_suffix`, so the 3 existing suffix tests cover live code.
- `export_image_to_asset` no longer calls `get_project()`. The `project_id` parameter stays.
- `_gcs_client` returns one cached client per project.
- `run_site_timeseries` and `run_seasonal_site_timeseries` share one private tail helper. The pixel-coverage warning still points at the user's call site.
- `export_site_collections_to_drive` has no `"dw_woody_cover"` default, and CHANGELOG `[Unreleased]` records it.
- `uv run pytest -q -m "not ee"` and `factory-check` PASS.

## Re-verified against v0.18.0 (audit was v0.11.0)
| Item | Current state | Action |
|---|---|---|
| Inlined suffix | `io.py:200-212` duplicates `_image_export_suffix` (`io.py:141`), which only tests call | Call the helper. Give it `date_property: str \| None` so `None` keeps today's "fallback only" behaviour |
| Unused `get_project()` | `io.py:306-307`: assigned, never used | Delete the 2 lines. Docstring: `project_id` is unused and kept for compatibility. Rewrite `test_io.py:119` to assert no lookup happens |
| `_gcs_client` per call | `io.py:380`. Called at `:407`, `:686`, `:1182`, `:1190`, `:1214` (manifest read, list, write per region) | `@functools.cache`. Autouse fixture in `test_io.py` clears the cache, so `mock_storage` / `storage=None` tests stay isolated. New test: two calls with the same project build one client |
| Shared workflow tail | `workflows.py:159-181` == `:755-777` (pixel check, region stats, Drive export) | Private `_reduce_and_export(...)`. `stacklevel` goes 3 → 4 because of the extra frame |
| `file_suffix="dw_woody_cover"` | `io.py:244`. No callers in tgbs_rs or CERK (`rg`) | See Q1 |

## Questions
1. **What should replace `file_suffix="dw_woody_cover"`?** **Decided (user): `None`.** **Recommendation:** `file_suffix: str | None = None`, the same default `export_image_collection_to_drive` uses. With `None`, filenames are `<site>_<date>` and task descriptions are `<site>_<date>`. This changes the output for any caller that relied on the old default; none was found. The alternative is to make it required, which breaks such callers loudly. Either way it gets a CHANGELOG `### Changed` entry.

## Tasks
### 1. io.py cleanups
- Files: `src/eetools/io.py`, `tests/test_io.py`, `CHANGELOG.md`
- Reuse: `_image_export_suffix`, `functools.cache`
- Tests:
  - Update the asset-project test.
  - Add `_gcs_client` cache test.
  - Add `export_site_collections_to_drive` test: no suffix by default.
  - Existing suffix and collection-export tests stay green.
- Verify: `factory-check --quick`, `uv run pytest -q tests/test_io.py`
- Est: ~30 added / ~35 removed

### 2. Shared workflow tail
- Files: `src/eetools/workflows.py`
- Reuse: `check_region_pixel_coverage`, `image_collection_to_region_stats_fc`, `export_table_to_drive` (already imported)
- Tests: existing `tests/test_workflows.py` wiring tests. Add one check that the coverage warning is attributed to the caller's file (`stacklevel`).
- Verify: `factory-check --quick`, `uv run pytest -q tests/test_workflows.py`
- Est: ~15 added / ~30 removed

## Risks / open points
- Long docstrings on the two workflow functions are left alone; sweep #127 handles them.
- `functools.cache` keeps EE's credentials for the whole session. A re-authentication mid-session needs a fresh process. That is acceptable for a library that is initialised once.
