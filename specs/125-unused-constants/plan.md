# Plan: unused constants (#125)

**Goal:** delete the unused index-band lists and settings-like constants, and keep the unused dataset facts.
**Acceptance:**
- The 13 names are gone from `constants.py` and from every reference.
- CHANGELOG `Removed` names the replacements.
- #69 is closed (no lists left to derive).
- `factory-check` passes.

**Decision (user, 2026-12-02):** "Delete A+B, keep C".
- A: S2/HLS/L8/L9/TM `*_INDEX_BANDS` and `*_ALL_BANDS`. `resolve_index_names(L8_BAND_MAP)`, `(S2_BAND_MAP)` and `(HLS_BAND_MAP)` reproduce each list exactly (checked on main).
- B: `DEFAULT_FILE_FORMAT`, `LANDTRENDR_NORMALIZED_INDICES`, `TERRACLIMATE_CLIMATOLOGY_BANDS`.
- C (kept): HLS scale/offset, `TERRAIN_BANDS`, the ECHOSAT/S1/DSWx/Satellite Embedding/PNV/VECEA/SoilGrids scales, the DSWx band names and class codes, `WDPA_GIS_AREA_FIELD`.

## Re-verification (main @ 5a8aaf4)
- An AST scan of `constants.py` against src, tests, README, docs, tgbs_rs, CERK and earth_engine found 27 names that nothing references, either outside the file or from other constants.
- `tests/test_constants.py::test_index_bands_are_subset_of_all_bands` only cross-checked the A lists against each other, so it is deleted with them.

## Tasks
### 1. Delete and record
- Files: `src/eetools/constants.py`, `tests/test_constants.py`, `CHANGELOG.md`
- Verify: `factory-check`
- Built by Claude directly (a mechanical deletion via AST line ranges; no Codex run).
