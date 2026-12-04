# Spec: local-raster companion module behind a `local` extra (#66)

## Goal
tgbs_rs (and soon #60's SMA) repeat small numpy/rasterio helpers on exported rasters: pixel area,
per-class areas, class histograms. Add `eetools.local`, the local analogues of eetools' EE helpers
(`ee.Image.pixelArea`, `zonal.summarize_class_areas`, `frequencyHistogram`), so tgbs_rs can switch to
it with byte-identical outputs, and so #60 has a home for its array helpers.

## Scope
- In: new module `src/eetools/local.py` with three public functions: `pixel_area`, `class_areas`,
  `frequency_histogram`.
- In: `pyproject.toml` optional extra `local = ["rasterio>=1.3"]`; `rasterio` also in the `dev` group so
  CI tests the path branch; mypy override for `rasterio.*` if its stubs need it; `uv.lock` refresh.
- In: tests `tests/test_local.py` (pure, no EE); CHANGELOG Unreleased `Added`; README one-line install note.
- Out: SMA (`fcls`, `sto_fractions`, endmember derivation) and `scipy`: #60 adds them to `local.py`
  and `scipy` to the `local` extra. The module docstring says so; no stubs or placeholders.
- Out: fixed-bin histograms and threshold bins (no caller in tgbs_rs today), raster reading/writing,
  polygon masking or exactextract wrappers (tgbs_rs keeps its `Stack` and `_pixels`).
- Out: editing tgbs_rs (the orchestrator opens that PR after the eetools release; see below).

## Behaviour
```python
pixel_area(source) -> float
```
- Area of one pixel in m² = `abs(t.a * t.e)` of an affine transform.
- `source`: an affine transform (anything with `.a` and `.e`, e.g. `rasterio.Affine`, `Stack.transform`)
  or a raster path (`str | os.PathLike`), opened with rasterio (imported lazily, so the numpy functions
  work without the extra).
- Example: 30 m UTM transform → `900.0`; callers wanting ha divide by `1e4` exactly as today.

```python
class_areas(classes, weights=None, pixel_area=1.0, codes=None) -> dict[int, float]
```
- Per-class area: `float(w[classes == c].sum() * pixel_area)` for each code `c` (this exact expression,
  so tgbs_rs sums stay bit-identical). `weights` defaults to ones (pixel counts); pass exactextract
  coverage fractions for partial cells.
- `classes`, `weights`: same-shape arrays, any dimension; masked arrays: masked cells are dropped.
- `codes`: the codes to report, zeros included (e.g. every Hansen lossyear code); default = sorted unique
  finite values of `classes`. Keys are `int(c)`.
- Example: `class_areas([1, 1, 2], [1.0, 0.5, 1.0], pixel_area=0.09, codes=[1, 2, 3])`
  → `{1: 0.135, 2: 0.09, 3: 0.0}`.
- Shares = `class_areas(v, w)[c] / w.sum()` (no separate function).

```python
frequency_histogram(values) -> dict[int, int]
```
- Counts per integer value, sorted by value: the shape of EE's `frequencyHistogram` output, so the same
  share code (tgbs_rs `_hist_shares`) can read local and EE histograms.
- Masked cells and non-finite values are dropped; remaining values cast to `int` first.
- Example: masked `[3, 1, 3, --, nan]` → `{1: 1, 3: 2}`.

Failure behaviour: `classes`/`weights` shape mismatch → `ValueError`. Nothing else is validated.

## tgbs_rs switch (follow-up PR after release; tgbs_rs already depends on rasterio)
| tgbs_rs location | today | becomes |
|---|---|---|
| `analysis/timeseries.py:87` `site_stats` | `abs(stack.transform.a * stack.transform.e)` | `pixel_area(stack.transform)` |
| `analysis/disturbance.py:73` `site_maps` | `abs(st.transform.a * st.transform.e) / 1e4` | `pixel_area(st.transform) / 1e4` |
| `analysis/fire.py:133` `_load_nbr` | same | `pixel_area(st.transform) / 1e4` |
| `analysis/baseline.py:252-255` `loss_by_year` | two `rasterio.open` blocks for px area | `pixel_area(lossyear) / 1e4`, `pixel_area(treecover) / 1e4` |
| `analysis/baseline.py:263-264` `loss_by_year` | `lw[ly == c].sum() * px_ha` per code | `class_areas(ly, lw, px_ha, codes)[c]` (one call per site) |
| `analysis/baseline.py:196-197,214-220` `summarize` | `rasterio.open` for px; `w[v == code].sum() / total` loop | `pixel_area(path)`; `class_areas(v, w)` then `/ total` |
| `figures/baseline_panels.py:209` `_categorical` | `np.unique(a.compressed().astype(int), return_counts=True)` | `h = frequency_histogram(a)`; `vals, counts = np.array(list(h)), np.array(list(h.values()))` |
- `pyproject.toml`: `eetools[local]` at the new tag. `forest_ha` (threshold sum), the disturbance/fire mask
  sums and `site_selection/predictors._hist_shares` stay as they are.
- Identity check: tgbs_rs's tests and a rerun of `baseline`, `disturbance`, `fire`, `timeseries` on the
  real-data copies must give identical tables.

## Acceptance criteria
- [ ] `pixel_area` returns `abs(a*e)` for a transform and for a GeoTIFF path written in `tmp_path` → `tests/test_local.py`
- [ ] `class_areas` matches the spec example, honours `codes` (zeros), defaults weights to counts, drops masked cells, and equals the tgbs_rs expression bit-for-bit on random float weights → `tests/test_local.py`
- [ ] `class_areas` raises `ValueError` on a shape mismatch → `tests/test_local.py`
- [ ] `frequency_histogram` matches the example (masked + NaN dropped, int keys, sorted) → `tests/test_local.py`
- [ ] `import eetools.local` and the two numpy functions work without importing rasterio → test asserts `"rasterio" not in sys.modules` after import (in a subprocess)
- [ ] `uv sync --extra local` resolves; `uv run pytest -q -m "not ee"` and `factory-check` pass; CHANGELOG entry

## Decisions from the interview
- Minimal scope behind a `local` extra: pixel area, class areas, histograms; SMA array helpers come with #60 (user, issue comment 2026-12-04).
- No SMA code or `scipy` in this issue; #60 adds both (orchestrator brief).
- Design for identical tgbs_rs outputs: same arithmetic expressions as the code they replace (orchestrator brief).
