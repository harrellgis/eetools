# Spec: spectral mixture analysis module, ported from tgbs_rs (#60)

## Goal
Port tgbs_rs's working local SMA maths (FCLS unmixing, NDFI, robust simplex-vertex endmembers, the
Souza QA checks) into eetools as plain-numpy functions, so tgbs_rs can import them with bit-identical
outputs and a second project can reuse them. Reference: tgbs_rs `analysis/unmix.py`,
`analysis/endmembers.py` at `3154bec`.

## Scope
- In: new module `src/eetools/sma.py` (not `local.py`: `local.py` is pixel/area summaries; SMA is its
  own feature area, and a later EE-side SMA can join it). Public:
  `CLASSES`, `OUTPUT_METRICS`, `SUM_TO_ONE_WEIGHT`, `VERTEX_MAX_ITER`, `VERTEX_TOL`,
  `fcls`, `sto_fractions`, `unmix_pixels`, `qa_row`, `candidates`, `vertex_spectra`.
- In: `scipy>=1.11` added to the `local` extra (and the `dev` group so CI runs it); imported lazily
  inside `fcls`, so `import eetools.sma` works without it. `uv.lock` refresh; mypy override for
  `scipy.*` if needed.
- In: `tests/test_sma.py` (pure, no EE): the generic tgbs_rs unit tests, ported with the same seeds,
  fixtures (`SPECTRA`, `sample`, `_mixed_pools`) and assertions.
- In: drop "SMA array helpers arrive with #60" from the `local.py` module docstring; CHANGELOG
  Unreleased `Added`; README extra note mentions scipy.
- Out: everything tied to tgbs_rs config, files or stacks (see the switch table): `EndmemberSet`,
  `SiteSample`, `Derivation`, `derive`, `derive_project`, `sample_site`, `freeze`/`load`/digest,
  `plot_spectra`, `write`, `unmix_stack`, `write_stack`, `run`, the reference-GV CV gate.
- Out: **endmember sensitivity check and out-of-range diagnosis.** Neither exists as code in tgbs_rs
  (`rg` over src, tests, scripts: no hits; CHANGELOG says the sensitivity evidence was gathered by
  hand for `qa_note`). There is nothing to port bit-identically; a sensitivity run is
  `{name: unmix_pixels(px, m) for name, m in sets.items()}`. Follow-up: #191.
- Out: MapBiomas-style unmixing, EE-side unmixing, MESMA libraries, `sensors/sentinel/preprocessing.py`
  changes (issue's later items; user decision 2026-12-04).
- Out: editing tgbs_rs (orchestrator opens that PR after the eetools release).

## Behaviour
Code is copied from tgbs_rs; only the parameter types change. Same arithmetic, same operation order,
same `np.quantile`/`np.median`/`argsort(kind="stable")`/`nnls`/`lstsq` calls.

```python
fcls(pixels, endmembers, weight=100.0) -> (fractions (n, k), rms (n,))        # unchanged
sto_fractions(pixels, endmembers, weight=100.0) -> fractions (n, k)            # unchanged
unmix_pixels(pixels, endmembers) -> dict[str, ndarray]                         # was em: EndmemberSet
qa_row(pixels, endmembers, out, *, rms_max=0.05, rms_stat="mean",
       in_range_min=0.98) -> dict[str, Any]                                    # was em, qa: EndmemberQA
candidates(refl, bands, woody_gv, woody_nonwoody, chm_valid, *, band_map=S2_BAND_MAP,
           chm_valid_min=0.9, gv_woody_min=0.9, gv_ndvi_top=0.05, npv_ndvi_max=0.3,
           npv_ndti_top=0.10, soil_ndvi_max=0.2, soil_mndwi_max=0.0,
           soil_ndti_bottom=0.10) -> dict[str, ndarray]                         # was rules: EndmemberRules
vertex_spectra(pools, fixed, top, min_px) -> (spectra, iterations, converged)  # unchanged
```
- `endmembers` is the `(n_bands, 4)` matrix with columns in `CLASSES` order (`GV, NPV, Soil, Shade`);
  tgbs_rs passes `em.matrix()`.
- `candidates` reads NDVI/NDTI/MNDWI bands through `band_map` keys `nir, red, swir1, swir2, green`
  (S2 default resolves to B8, B4, B11, B12, B3: the bands tgbs_rs hardcodes), so no band names are
  hardcoded and Landsat/HLS maps work too.
- Keyword defaults equal tgbs_rs's `EndmemberRules`/`EndmemberQA` defaults (Souza et al. 2013); they
  live in the signatures, like other eetools method defaults (not sensor constants).
- Example: `px = frac @ M.T` for Dirichlet `frac` → `fcls(px, M)[0] ≈ frac` (atol 1e-4), RMS < 1e-5;
  `unmix_pixels(SPECTRA["GV"][None], M)["NDFI"] == 1`; an all-shade pixel gives NaN NDFI and GV_shade.
- Failure: `fcls` raises `ValueError` on a non-finite endmember matrix (as today). Nothing else new.

## tgbs_rs switch (follow-up PR after the eetools release)
| tgbs_rs | becomes |
|---|---|
| `unmix.fcls`, `sto_fractions`, `SUM_TO_ONE_WEIGHT`, `_SHADE_EPS`, `_RANGE_TOL`, `OUTPUT_METRICS` | deleted; import from `eetools.sma` |
| `unmix.unmix_pixels(px, em)` | `sma.unmix_pixels(px, em.matrix())` at its 2 call sites (`unmix_stack`, `endmembers.write`) |
| `unmix.qa_row(px, em, out, qa)` | thin call `sma.qa_row(px, em.matrix(), out, rms_max=qa.rms_max, rms_stat=qa.rms_stat, in_range_min=qa.in_range_min)` |
| `endmembers.candidates(..., rules)` | `sma.candidates(..., **rules.model_dump(include={8 rule fields}))` inside `derive` |
| `endmembers.vertex_spectra`, `_plane_distance`, `VERTEX_*`, `_nd` | deleted; import from `eetools.sma` |
| `endmembers.CLASSES` | re-exported from `eetools.sma` |
- tgbs_rs keeps: `config.EndmemberRules/EndmemberQA/Endmembers`; `EndmemberSet` (matrix, digest),
  `SiteSample`, `Derivation`, `WriteResult`; `derive` (pooling, min_px/min_sites, borrow, selection
  meta), `derive_project`, `baseline_dry_period`, `sample_site`, `freeze`/`load` (YAML, digest),
  `plot_spectra`, `write`; `UnmixResult`, `unmix_stack`, `write_stack`, `_band_meta`, `run` (stack
  I/O, polygon scope, reference-GV CV gate, `unmix_qa.csv`).
- `pyproject.toml`: `eetools[local]` at the new tag (tgbs_rs already has scipy).
- Identity: tgbs_rs's tests and saved snapshots unchanged; endmember digests unchanged.

## Acceptance criteria
- [ ] `fcls` recovers known fractions; constraints hold outside the simplex; non-finite matrix raises → `tests/test_sma.py`
- [ ] `unmix_pixels` NDFI/GV_shade cases incl. all-shade NaN and the three-way formula → `tests/test_sma.py::test_ndfi_and_gv_shade`
- [ ] `sto_fractions` leaves range for a too-bright pixel; `qa_row` pass/fail, range test, `rms_stat`, empty input → ported `test_qa_*`
- [ ] `candidates` follows the rules and the `chm_valid` gate; a Landsat-style `band_map` gives the same masks on renamed bands → `tests/test_sma.py`
- [ ] `vertex_spectra` recovers extremes where the median does not; keeps fixed classes; `top=1` is the median with 0 iterations → ported tests
- [ ] Bit-identity: a scratch script runs tgbs_rs `3154bec` and this branch on the same random inputs (fcls, sto, unmix_pixels, qa_row, candidates, vertex_spectra) and `np.array_equal`/`==` holds for every output → recorded in `review.md`
- [ ] `import eetools.sma` does not import scipy (subprocess test); `uv run pytest -q -m "not ee"` and `factory-check` pass; CHANGELOG entry

## Decisions from the interview
- Port tgbs_rs's local implementation as-is; EE-side unmixing and MESMA later (user, issue comment 2026-12-04).
- Generic maths only, plain parameters, no tgbs_rs config types; scipy in the `local` extra (orchestrator brief).
- Module location `sma.py`, not `local.py` (user, spec gate 2026-12-04).
- Sensitivity check and out-of-range diagnosis left out: no tgbs_rs code to port; tracked in #191 (user, spec gate 2026-12-04).
- Spec approved as written (user, spec gate 2026-12-04).
