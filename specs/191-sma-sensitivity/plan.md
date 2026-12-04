# Plan: SMA endmember sensitivity check and out-of-range diagnosis (#191)

Spec: `spec.md` · Budget: ~70 lines added under `src/` (tests and docs not counted)

## Reuse map
- `src/eetools/sma.py:56 unmix_pixels`: unmix each set once; its dict feeds `qa_row` and the means/MADs.
- `src/eetools/sma.py:107 qa_row`: per-set QA fields, kwargs passed through unchanged; its empty-pixel branch.
- `src/eetools/sma.py:83 sto_fractions`, `_RANGE_TOL`: the diagnostic solve and tolerance for `out_of_range` (same test as `qa_row`).
- `src/eetools/sma.py:22 fcls`: FCLS fractions for the residual `pixels - frac @ endmembers.T`.
- `CLASSES`, `OUTPUT_METRICS`: row keys (metrics = `OUTPUT_METRICS` minus `RMS`).
- `tests/test_sma.py:13 SPECTRA, TRUE_EM, BANDS`; `:90` inside + `1.5 × GV` pixel pattern from the range test.

## Tasks
### 1. `endmember_sensitivity`
- Files: `src/eetools/sma.py`, `tests/test_sma.py`, `CHANGELOG.md`
- Reuse: `unmix_pixels`, `qa_row`, `OUTPUT_METRICS`
- Test first: `test_sensitivity_baseline_matches_qa_row` (baseline row = `{"set", **qa_row}` fields, `mad_*` == 0); `test_sensitivity_perturbed_set` (darker Soil set: `mad_Soil > 0`, row order = `sets` order, `baseline=` second key makes that row's MADs 0); `test_sensitivity_raises` (empty `sets`, unknown `baseline`); empty pixels give NaN means/MADs.
- Verify: `factory-check --quick` + `env -u PROJ_DATA uv run pytest -q tests/test_sma.py -k sensitivity`
- Est: ~35 lines

### 2. `out_of_range`
- Files: `src/eetools/sma.py`, `tests/test_sma.py`, `CHANGELOG.md`
- Reuse: `sto_fractions`, `fcls`, `_RANGE_TOL`, `CLASSES`
- Test first: `test_out_of_range_rows` (95 inside + 5 at `1.5 × GV`: 8 rows class × side; `GV/high` and `Shade/low` share 0.05 with positive `resid_B8`; others share 0 and NaN residuals); `test_out_of_range_matches_qa_row` (`1 - low - high == in_range_<class>`); `test_out_of_range_raises` (bands length ≠ columns); empty pixels: n_px 0, share NaN.
- Verify: `factory-check --quick` + `env -u PROJ_DATA uv run pytest -q tests/test_sma.py -k out_of_range`
- Est: ~35 lines

## Risks / open points
- None. Researcher subagent skipped: the reuse map is one module, read in full while writing the spec.
