# Plan: VIIRS continuity for MODIS fire and phenology (#78)

Spec: `spec.md` · Budget: ~110 lines added under `src/` (tests and docs not counted)

## Reuse map
- `src/eetools/sensors/modis/masking.py:40 add_modis_burned_band`: add `burn_date_band: str = MODIS_BURN_DATE_BAND` keyword; VIIRS calls it with `VIIRS_BURN_DATE_BAND`.
- `src/eetools/sensors/modis/preprocessing.py:242 get_modis_burned_area_collection`: template for `get_viirs_burned_area_collection` (validate → filter → select → map).
- `src/eetools/sensors/modis/preprocessing.py:537-605 days_since_epoch, _mcd12q2_year, get_mcd12q2`: template for `get_vnp22q2`; reuse `days_since_epoch` (difference of 2000 and year offsets) and `set_year`.
- `src/eetools/utils.py validate_collection_date_range, validate_collection_year_range`: date/year validation.
- `src/eetools/sensors/firms/preprocessing.py add_fire_band, get_firms, firms_counts`: add `source`; per-source collection/bands/fire rule chosen from constants.
- `src/eetools/constants.py:208-214` (MCD64A1), `:1345-1392` (FIRMS, MCD12Q2): place new constants beside them.

## Tasks
### 1. VNP64A1 burned area
- Files: `src/eetools/constants.py`, `src/eetools/sensors/modis/masking.py`, `src/eetools/sensors/viirs/preprocessing.py`, `tests/test_viirs.py`
- Reuse: `add_modis_burned_band` (new keyword), MODIS builder template.
- Test first: mocked collection ID/bands/map wiring; `ee` test: Burn_Date masked + QA 3 → 0, Burn_Date 200 + QA 3 → 1, QA 2 → masked.
- Verify: `factory-check --quick` + `uv run pytest -q -m "not ee" tests/test_viirs.py tests/test_modis.py`
- Est: ~35 lines

### 2. NOAA-20 active fire `source`
- Files: `src/eetools/constants.py`, `src/eetools/sensors/firms/preprocessing.py`, `tests/test_firms.py`
- Reuse: `get_firms`, `firms_counts`, `add_fire_band`.
- Test first: `source="noaa20"` loads `NASA/LANCE/NOAA20_VIIRS/C2`, selects its bands, fire = confidence ≥ 1 masked to `Bright_ti4`; bad source raises; `modis` path unchanged.
- Verify: `factory-check --quick` + `uv run pytest -q -m "not ee" tests/test_firms.py`
- Est: ~35 lines

### 3. VNP22Q2 phenology (after questions.md Q1/Q2)
- Files: `src/eetools/constants.py`, `src/eetools/sensors/viirs/preprocessing.py`, `tests/test_viirs.py`
- Reuse: `days_since_epoch`, `set_year`, `validate_collection_year_range`.
- Test first: band map renames, date → DOY offset, NumCycles per Q1.
- Est: ~40 lines

### 4. Docs
- Files: `docs/subpackages/sensors.md`, `README.md`, `CHANGELOG.md`

## Risks / open points
- VNP22Q2 epoch ±1 day (questions.md Q2); checked by the `slow` test.
