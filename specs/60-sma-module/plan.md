# Plan: spectral mixture analysis module, ported from tgbs_rs (#60)

Spec: `spec.md` · Budget: ~230 lines added under `src/` (tests and docs not counted)

## Reuse map
- `~/Repos/tgbs_rs/src/tgbs_rs/analysis/unmix.py:41-158` (`SUM_TO_ONE_WEIGHT`, `_SHADE_EPS`, `_RANGE_TOL`, `OUTPUT_METRICS`, `fcls`, `unmix_pixels`, `sto_fractions`, `qa_row`): copy verbatim; `em` → `endmembers` matrix, `qa: EndmemberQA` → `rms_max`, `rms_stat`, `in_range_min` keywords.
- `~/Repos/tgbs_rs/src/tgbs_rs/analysis/endmembers.py:34` `CLASSES`, `:116-226` (`_nd`, `candidates`, `VERTEX_*`, `_plane_distance`, `vertex_spectra`): copy verbatim; `rules: EndmemberRules` → 8 keyword thresholds (defaults from tgbs_rs `config.py:165-174`); hardcoded `B8/B4/B11/B12/B3` → `band_map["nir"/"red"/"swir1"/"swir2"/"green"]`.
- `src/eetools/constants.py:67` `S2_BAND_MAP`: default `band_map`.
- `~/Repos/tgbs_rs/tests/test_unmix.py:19-120`, `tests/test_endmembers.py:26-140`, `tests/_stackfixtures.py:19-24` (`SPECTRA`): port the generic tests with the same seeds and assertions; `EndmemberQA(...)` → keywords, `EndmemberRules()` → defaults.
- `tests/test_local.py` subprocess import test: pattern for "import does not load scipy".
- Deps already done before task 1 (needs network): `scipy>=1.11` in `local` extra + `dev` group, mypy override, `uv.lock`.

## Tasks
### 1. Unmixing, NDFI and QA
- Files: `src/eetools/sma.py` (new), `tests/test_sma.py` (new)
- Reuse: unmix.py items above; `CLASSES`.
- Test first: ported `test_fcls_recovers_known_fractions`, `test_fcls_constraints_hold_outside_the_simplex`, `test_ndfi_and_gv_shade`, `test_sto_fractions_can_leave_range`, `test_qa_pass_inside_simplex`, `test_qa_range_fails_outside_simplex_although_fcls_is_in_range`, `test_qa_rms_stat_and_threshold`; plus non-finite endmember `ValueError` and `import eetools.sma` leaves scipy unloaded (subprocess).
- Verify: `factory-check --quick` + `uv run pytest -q tests/test_sma.py`
- Est: ~140 src lines

### 2. Candidate rules and robust vertex endmembers
- Files: `src/eetools/sma.py`, `tests/test_sma.py`
- Reuse: endmembers.py items above; `S2_BAND_MAP`.
- Test first: ported `test_candidates_follow_rules`, `test_chm_valid_gate`, `test_vertex_recovers_extremes_median_does_not`, `test_vertex_keeps_fixed_classes`; plus a renamed-band `band_map` giving identical masks.
- Verify: `factory-check --quick` + `uv run pytest -q tests/test_sma.py`
- Est: ~90 src lines

### 3. Docs (Claude)
- Files: `src/eetools/local.py` (docstring line), `CHANGELOG.md`, `README.md` (extras table row)
- Verify: `factory-check --quick`
- Est: ~1 src line

## Risks / open points
- Bit-identity rests on copying the arithmetic exactly; checked by a scratch cross-run against tgbs_rs `3154bec` in review.
