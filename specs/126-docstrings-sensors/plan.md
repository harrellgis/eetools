# Plan: Docstrings: sensors/ (#126)

Small path (chore, docstrings only). Budget: net negative lines; no code lines change.

**Goal:** factory-format docstrings across `src/eetools/sensors/` (`conventions/python.md`), following `docs/subpackages/sensors.md`.

**Acceptance:**
- `docstring_check.py` on every .py under `src/eetools/sensors/` reports nothing (59 findings in 29 files at the start).
- `docstring_only.py main` exits 0.
- `factory-check` passes.
- Dropped rationale is logged briefly in `specs/126-docstrings-sensors/dropped.md`: removed sentences only, not copies of whole old docstrings (git history keeps those). Caller-relevant facts stay in Args/Returns/Raises: units, scale factors, band names, mask semantics, validity ranges, data records and years, side effects.

## Tasks
### 1. indices, texture, assets, masking, sentinel/, sentinel1/, landsat/, dswx/, dynamicworld/, hansen/, modis/ (≈29 findings)
### 2. canopy_height/, wdpa/, chirps/, palsar/, isda/, esa_cci_biomass/, dem/, bii/, vecea/, terraclimate/, soilgrids/, sm2rain/, satellite_embedding/, pnv/, hydro/, esa/ (≈30 findings)
