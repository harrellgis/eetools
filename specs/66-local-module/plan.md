# Plan: local-raster companion module behind a `local` extra (#66)

Spec: `spec.md` · Budget: ~60 lines added under `src/` (tests and docs not counted)

## Reuse map
- `pyproject.toml:27` `[project.optional-dependencies] notebook`: pattern for the new `local` extra.
- `README.md:63-72` extras table and install lines: add a `local` row/line in the same style.
- `src/eetools/zonal.py:412` `summarize_class_areas`, `zonal.py:461` histograms: EE analogues to name-match (area in m², class codes).
- `rasterio` (new, optional): `rasterio.open(path).transform`; lazy import inside `pixel_area`.
- numpy only for `class_areas` / `frequency_histogram` (`np.ma.getmaskarray`, `np.unique(..., return_counts=True)`).

## Tasks
### 1. `local` extra + dev dependency + lock (Claude: needs network for `uv lock`)
- Files: `pyproject.toml`, `uv.lock`
- Test first: n/a (dependency wiring); `uv sync --extra local` resolves.
- Verify: `uv lock` then `uv sync --frozen` and `ls .venv/lib/python*/site-packages | rg rasterio`
- Est: ~4 lines

### 2. `eetools.local` with the three functions (Codex)
- Files: `src/eetools/local.py`, `tests/test_local.py`, `CHANGELOG.md`, `README.md`, `pyproject.toml` (mypy override only if needed)
- Reuse: numpy; rasterio lazily for paths.
- Test first: `tests/test_local.py` covering every acceptance criterion (transform + tmp_path GeoTIFF, class_areas example/codes/counts/masked/bit-identity/shape error, frequency_histogram example, no-rasterio import via subprocess).
- Verify: `factory-check --quick` + `uv run pytest -q tests/test_local.py`
- Est: ~60 lines

## Risks / open points
- rasterio wheels on CI's Python: standard manylinux/macOS wheels exist for 3.11+.
