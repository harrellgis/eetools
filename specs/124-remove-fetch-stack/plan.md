# Plan: remove fetch_stack (#124)

**Goal:** delete eetools `fetch_stack`, a dispatcher with one back-end and no callers.
**Acceptance:**
- `fetch_stack`, `_FETCH_BACKENDS` and `test_fetch_stack_dispatches_to_gcs_batch` are gone.
- CHANGELOG Unreleased `Removed` points to `export_image_to_gcs`.
- #68 is reworded as a standalone computePixels function.
- `factory-check` passes.

**Decision (user, 2026-12-02):** "Remove both". The tgbs_rs `fetch` config is removed in a separate tgbs_rs PR.

## Re-verification (main @ e3b1781)
- `io.py:868` `fetch_stack` only calls `export_image_to_gcs`.
- Its only caller is its own test (`tests/test_io.py:712`); tgbs_rs, CERK and earth_engine don't call it.

## Tasks
### 1. Delete and record
- Files: `src/eetools/io.py`, `tests/test_io.py`, `CHANGELOG.md`
- Verify: `factory-check`
- Built by Claude directly (a deletion of about 40 lines; no Codex run).
