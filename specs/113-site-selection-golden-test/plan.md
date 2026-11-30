# Plan: golden pure test for the site-selection workflows (#113)

Small path (chore). Budget: ~370 lines, one test file. No `src/` changes.

**Goal:** a pure test (no Earth Engine) that runs both site-selection workflows end to end and pins their output, as the safety net for the port to tgbs_rs.
**Acceptance:**
- [ ] `tests/test_site_selection_golden.py` runs under `pytest -m "not ee"` and passes on current `main`
- [ ] it executes `_run`, `_score_rung` and `_assemble` for both `identify_reference_sites` and `identify_degraded_sites`
- [ ] it pins ranked cell IDs, ranks and key scores; a deliberate scoring-weight change makes it fail (checked by hand, not committed)
- [ ] self-contained: no imports from other test files; the package path is one constant at the top
- [ ] nothing under `src/` changes

## Reuse map
- Grid and cell IDs: `domain.load_focal_geometry`, `build_candidate_grid`, `apply_exclusions`, `make_cell_id` (`site_selection/domain.py`).
- Family columns: `predictors.families(ctx)` / `output_columns(bands, stats)` (`site_selection/predictors.py`).
- Builders: style of `tests/test_site_selection_types.py:159` (`FocalProfile`) and `tests/test_site_selection_robustness.py:329`.

## Tasks
### 1. Builders + reference run
- Files: `tests/test_site_selection_golden.py`
- Focal box > screening cell (k=1, coarse level only), tiers (4, 8, 12) km; pre-filled tables for stage1, climate, env, ndvi, nbar, fraction, dw_coarse, dw_landuse, labels; `ScreeningTables` test subclass skipping `check_key`; stubs `check_required_assets`, `shapely_to_ee`, `profile_focal`; `end_year=2024`, `use_embeddings=False`, non-forest focal class.
- Pin: `ranked` index, `rank`, `rank_score`, `intactness`, `env_sim`; pool `gate_reason`.
- Verify: `uv run pytest -q tests/test_site_selection_golden.py` + `factory-check --quick`
- Est: ~250 lines

### 2. Degraded run
- Same file; generic conversion pathway, `signature_mode="rules"`, `project_start_year=2021`; add ndvi_base, nbar_base, conversion columns; stubs `reduce_focal_anchor_state`, `reduce_dw_context`.
- Pin: ranked IDs, degradation/gate columns, pool `gate_reason`.
- Est: ~120 lines

## Known gaps
k>1 refinement, natural-cover pathways, embeddings, S2 anchor: follow-up golden cases if the port needs them.
