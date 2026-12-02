# Plan: remove stale API remnants (#121)

Small path (chore). Budget: ~25 added / ~55 removed (code, tests, CHANGELOG).

**Goal:** remove leftover compatibility shims and project-specific defaults from the public API, and correct stale guidance.
**Acceptance:**
- `get_fitted_stack` has no `dist_dir` parameter.
- `build_baseline_layers` / `export_baseline_layers` have no `aoi=` alias.
- `add_year_shading` / `add_year_markers` take the dates as required arguments. The labels keep generic defaults.
- AGENTS.md explains how to add an index as the code does it today.
- CHANGELOG `[Unreleased]` lists every public change under `### Removed` / `### Changed`.
- `uv run pytest -q -m "not ee"` and `factory-check` PASS.

## Re-verified against v0.18.0 (audit was v0.11.0)
Callers searched with `rg` across `~/Repos` (tgbs_rs, CERK; the NS fork excluded): none outside eetools for any of these.

| Item | Current state | Action |
|---|---|---|
| `get_fitted_stack(dist_dir=)` | `landtrendr/outputs.py:203`. Documented as "unused; retained for signature compatibility" | Remove the parameter, its comment and its docstring line, plus the stray `dist_dir` remark in the body docstring. The `DIST_DIR` import stays if other functions use it |
| `aoi=` alias | `workflows.py:349-383` and `:495-541`. Deprecated in **0.7.1**, 11 releases ago | Remove the keyword, the warning branch and the docstring lines. The `region is None` check stays. Drop the `aoi` cases from `test_build_baseline_layers_errors_and_deprecated_aoi` (rename the test). Drop the `warnings` import if it's no longer used |
| Year shading/marker defaults | `visualization/plots.py:7-16`, `:43-49`. Defaults are one project's 2023/2025 dates | Make `dry_start, dry_end, wet_start, wet_end` (shading) and `dry_date, wet_date` (markers) required. Labels default to `"Dry year"` / `"Wet year"` in both. Update `tests/test_plots.py` to pass dates |
| `calc_veg_indices` guidance | `AGENTS.md:29` says to wire new indices into `calc_indices` / `calc_veg_indices`. In fact an index is added by registering it in `INDEX_REGISTRY` (`sensors/indices.py:1097`). `calc_veg_indices` is called only by its own test | Fix the AGENTS.md line. See Q1 for the function |
| Pre-0.7.2 manifest branch | `io.py:1240-1247` (`_pending_state`: no `task_id` → pending) | See Q2 |

## Questions
1. **`calc_veg_indices`: keep or drop?** **Decided (user): fix guidance, defer to #122 (comment posted).** It is an unreferenced public function, which is decision #122's territory. **Recommendation:** in this PR, fix only the AGENTS.md guidance. Add `calc_veg_indices` (and `VEG_CORE_INDICES`) to #122's list with a comment there, so it gets the same delete/deprecate/test decision as the others. The comment is posted only if you say yes.
2. **Pre-0.7.2 manifest branch: keep or drop?** **Decided (user): keep.** Dropping it is only safe if no bucket still holds a manifest without `task_id`. If one does, removing the branch would mean `_task_state(None)` runs instead of the clear "treating it as pending" log. **Recommendation: keep it.** It's 8 lines, it fails safe, and checking the buckets means listing GCS for every project. If you'd rather drop it, tell me the buckets and I'll list their manifests first (read-only, no EECU).

## Tasks
### 1. Remove the shims and defaults
- Files: `src/eetools/landtrendr/outputs.py`, `src/eetools/workflows.py`, `src/eetools/visualization/plots.py`, `tests/test_workflows.py`, `tests/test_plots.py`, `CHANGELOG.md`, `AGENTS.md`
- Reuse: none needed (deletions)
- Tests:
  - Updated plot tests pass explicit dates.
  - New: calling without dates raises `TypeError`.
  - New: `build_baseline_layers(aoi=...)` raises `TypeError`.
- Verify: `factory-check --quick`, `uv run pytest -q -m "not ee"`
- Est: ~25 added / ~55 removed

## Risks / open points
- These are breaking public changes (keyword removals and new required arguments), so the next release should be a minor bump. No release or tag is cut without asking you.
