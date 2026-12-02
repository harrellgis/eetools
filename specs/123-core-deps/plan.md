# Plan: google-cloud-storage and python-dotenv stay core (#123)

**Goal:** remove the dead optional-import guards for two dependencies that are always installed.
**Acceptance:**
- `io.py` imports `google.cloud.storage` plainly; `_GCS_IMPORT_ERROR`, both `storage is None` checks and their `ImportError` docstring lines are gone.
- The `gcs` extra is gone from `pyproject.toml`, `uv.lock` is refreshed, and no `eetools[gcs]` mention remains.
- `_config.py` calls `load_dotenv()` unguarded.
- The three tests built on a missing `storage` are deleted.
- `factory-check` passes.

**Decision (user, 2026-12-02):**
- google-cloud-storage: "Delete guard + extra". `earthengine-api` itself requires it, so it can never be missing.
- python-dotenv: "Keep core, drop guard". `.env` loading on import is unchanged.

Budget: about 10 lines added, about 50 removed.

## Re-verification (main @ 43a5b8c)
- `uv tree --invert --package google-cloud-storage` shows `earthengine-api` requiring it.
- `pyproject.toml:13,20` lists both dependencies as core.
- tgbs_rs declares `eetools[gcs]` and `google-cloud-storage` directly (`pyproject.toml:12,24`). After this change uv only warns about the missing extra; tgbs_rs drops `[gcs]` when it next repins.

## Tasks
### 1. Remove the guards and the extra
- Files:
  - `src/eetools/io.py`: import; `_GCS_IMPORT_ERROR`; checks at about lines 374 and 1295; `ImportError` lines in the Raises sections at about 372, 644, 713, 785, 1144 and 1288
  - `src/eetools/_config.py`: comment and guard
  - `src/eetools/zonal.py:614` and `src/eetools/sensors/chirps/preprocessing.py:377`: drop the `eetools[gcs]` mention
  - `README.md:429`: drop `(eetools[gcs])`
  - `pyproject.toml`: the `gcs` extra and its comment
  - `uv.lock`: `uv lock`
  - `tests/test_io.py`: delete `test_skip_existing_without_storage_raises_clear_import_error`, `test_skip_existing_false_needs_no_storage` and `test_export_composites_per_site_needs_storage`
- CHANGELOG Unreleased:
  - `### Removed`: the `gcs` extra (google-cloud-storage is core and required by earthengine-api; drop `[gcs]` from dependents)
  - `### Changed`: no `ImportError` fallback for a missing google-cloud-storage or python-dotenv
- Verify: `factory-check`.
