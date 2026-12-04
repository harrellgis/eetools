# Spec: SMA endmember sensitivity check and out-of-range diagnosis (#191)

## Goal
Two plain-numpy helpers in `eetools.sma`, built on `unmix_pixels`/`qa_row`/`sto_fractions`:
re-unmix the same pixels under alternative endmember sets and report QA plus how far the outputs
move from a baseline set; and say, per class and band, which pixels fall outside the simplex and
which bands push them out. Replaces the hand-gathered evidence behind tgbs_rs's `qa_note`, and is
the generic core of tgbs_rs#71 (`tgbs unmix --sensitivity`). New design: nothing to port.

## Scope
- In: `src/eetools/sma.py`: `endmember_sensitivity`, `out_of_range`; `tests/test_sma.py` (pure);
  CHANGELOG Unreleased `Added`.
- Out: anything tied to tgbs_rs config, stacks, years or rescale (focal pct, paired intervals,
  `unmix_sensitivity.csv`, the frozen-set reproduction of `tgbs rescale`): tgbs_rs#71 keeps those.
- Out: building alternative sets (per-year derivation, MESMA libraries): the caller passes matrices.
- Out: EE-side unmixing; plotting; pandas return types (records are `list[dict]`, like `qa_row`).
- Out: a release (orchestrator / user decide); editing tgbs_rs.

## Behaviour
```python
endmember_sensitivity(pixels, sets, *, baseline=None, rms_max=0.05, rms_stat="mean",
                      in_range_min=0.98) -> list[dict[str, Any]]
out_of_range(pixels, endmembers, bands) -> list[dict[str, Any]]
```
- `sets`: `{name: (n_bands, 4) matrix}`, columns in `CLASSES` order, same band order as `pixels`.
  `baseline`: a key of `sets`, default the first key.
- `endmember_sensitivity`: one row per set, in `sets` order:
  `{"set": name, **qa_row(...), "mean_<m>": ..., "mad_<m>": ...}` for `m` in `OUTPUT_METRICS`
  minus RMS (`GV, NPV, Soil, Shade, GV_shade, NDFI`). `mean_<m>` is the nanmean over pixels;
  `mad_<m>` is the nanmean of `|out_set[m] - out_baseline[m]|` per pixel (0 for the baseline row).
  Each set is unmixed once; QA kwargs pass straight to `qa_row`.
- `out_of_range`: diagnostic solve `sto = sto_fractions(pixels, endmembers)`; FCLS residual
  `r = pixels - fcls(...)[0] @ endmembers.T`. One row per class × side (`low`: sto < -tol,
  `high`: sto > 1 + tol, tol = `_RANGE_TOL`, the same test as `qa_row`), 8 rows:
  `{"class", "side", "n_px", "share", "resid_<band>": mean r over those pixels}`
  (NaN residuals when `n_px == 0`). The residual sign says which bands the joint FCLS fit
  under- (positive) or over-predicts for those pixels; it is a fit trade-off, not a per-band limit.
- Example: pixels inside the `TRUE_EM` simplex plus 5 % at `1.5 × GV` → the `GV/high` row has
  share 0.05 and positive `resid_B8`; `Shade/low` share 0.05; other rows share 0.
  `endmember_sensitivity(px, {"true": TRUE_EM, "dark_soil": M2})` → `true` row `mad_*` all 0,
  `dark_soil` row `mad_Soil > 0`.
- Failure: `ValueError` if `sets` is empty, `baseline` is not a key, or `bands` length differs
  from `pixels.shape[1]`; a non-finite matrix raises in `fcls` (as today). Empty `pixels`: rows
  follow `qa_row`'s empty case (NaN means/MADs; `out_of_range` n_px 0, share NaN).

## What tgbs_rs#71 would call
```python
sets = {"frozen": em.matrix(), **{f"year_{y}": s.matrix() for y, s in per_year.items()}}
rows = sma.endmember_sensitivity(px, sets, baseline="frozen", rms_max=qa.rms_max,
                                 rms_stat=qa.rms_stat, in_range_min=qa.in_range_min)
diag = sma.out_of_range(px, em.matrix(), stack.bands)   # for failing site-periods
```
Per site-period and scope, as `unmix_stack` calls `qa_row` today; tgbs_rs adds its own keys
(site, period, scope) and keeps the stack-level re-unmix + rescale for the focal-pct comparison.

## Acceptance criteria
- [ ] Baseline row: `mad_*` == 0 and its QA fields equal `qa_row(px, M, unmix_pixels(px, M))` → `test_sensitivity_baseline_matches_qa_row`
- [ ] A perturbed set moves the expected metric (`mad_Soil > 0`), rows keep `sets` order, `baseline=` picks the reference → `test_sensitivity_*`
- [ ] Empty `sets`, unknown `baseline`, wrong `bands` length raise `ValueError` → `test_*_raises`
- [ ] `out_of_range` example above: shares and residual sign per row; inside-simplex input gives all-zero shares → `test_out_of_range_*`
- [ ] `out_of_range` shares agree with `qa_row`'s `in_range_<class>` (`1 - low - high`) → test
- [ ] `env -u PROJ_DATA uv run pytest -q -m "not ee"` and `env -u PROJ_DATA factory-check` pass; CHANGELOG entry

## Decisions from the interview
- Per-set rows: `qa_row` fields + `mean_<m>` + `mad_<m>` vs a baseline (user, spec gate 2026-12-04).
- `baseline=` names a key of `sets`, default the first (user, spec gate 2026-12-04).
- `out_of_range`: 8 class × side rows with `n_px`, `share`, `resid_<band>`; no masks (user, spec gate 2026-12-04).
- Records as `list[dict]`, not DataFrames (user, spec gate 2026-12-04).
- Spec approved as written (user, spec gate 2026-12-04).
