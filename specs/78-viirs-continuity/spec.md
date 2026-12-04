# Spec: VIIRS continuity for MODIS fire and phenology (#78)

## Goal
MODIS Terra/Aqua end in 2027. tgbs_rs reads MCD64A1 (burned area) and MCD12Q2 (phenology) through eetools. Add VIIRS builders whose outputs have the same band names, types and units as the MODIS builders, so a caller can switch per year with no downstream change. Decision (issue, 2026-12-04): tgbs_rs keeps MODIS for years MODIS covers and uses VIIRS only for years it lacks.

## Scope
- In (all in existing modules; no new subpackage):
  - `constants.py`: `VIIRS_BURNED_AREA_COLLECTION = "NASA/VIIRS/002/VNP64A1"`, its bands, burn-date band, QA valid bits; `VIIRS_PHENOLOGY_COLLECTION = "NASA/VIIRS/002/VNP22Q2"` and a `VIIRS_PHENOLOGY_BAND_MAP` {VNP22Q2 name → MCD12Q2 name}; `FIRMS_NOAA20_COLLECTION = "NASA/LANCE/NOAA20_VIIRS/C2"` and its bands/confidence encoding. Provenance comment cites the 2026-12-04 metadata check and the probe.
  - `sensors/viirs/preprocessing.py`:
    - `get_viirs_burned_area_collection(aoi, start_date, end_date)`: mirrors `get_modis_burned_area_collection` (`modis/preprocessing.py:242`). Adds the same uint8 `burned` band (1 burned, 0 unburned, masked where QA is not valid land). Reuses `add_modis_burned_band` (`modis/masking.py:40`) by giving it a `burn_date_band` keyword (default unchanged).
    - `get_vnp22q2(aoi, start_year, end_year, bands=None)`: mirrors `get_mcd12q2` (`modis/preprocessing.py:567`): one image per product year, `year` + `system:time_start` = 1 January, bands renamed to the MCD12Q2 names (`NumCycles`, `MidGreenup_1`, `MidGreenup_2`, …), dates as int16 day-of-year of the product year (1 January = 1), fill masked. Only VNP22Q2 bands with an MCD12Q2 counterpart are offered.
  - `sensors/firms/preprocessing.py`: NOAA-20 VIIRS 375 m active fire (from 2023-10-08). `get_firms` / `firms_counts` gain `source: Literal["modis", "noaa20"] = "modis"`; `noaa20` reads the LANCE collection and builds the same 0/1 `fire` band from its confidence. SNPP is not offered (delivery ended 2026-11-01). Shape pending Q3.
  - Tests: mocked (constants, band renaming, collection IDs, `source` dispatch); synthetic `ee` tests (burned flag from Burn_Date/QA codes; date → day-of-year conversion); one `slow` real-data test per product.
  - `docs/subpackages/sensors.md` note, README sensor table, `CHANGELOG.md` `[Unreleased]`.
- Out:
  - A merged MODIS→VIIRS builder or automatic per-year switching inside eetools (the caller picks; tgbs_rs owns its cutover years).
  - Cross-sensor calibration of burned area (VNP64A1 vs MCD64A1) or phenology dates.
  - VNP22Q2 bands without an MCD12Q2 counterpart (e.g. growing-season length, rank, area).
  - SNPP active fire; VIIRS FIRMS archive (`FIRMS` asset is MODIS only).
  - Version bump, tag, release; the tgbs_rs PR (orchestrator opens it after release).

## Behaviour
- `get_viirs_burned_area_collection(site, "2024-01-01", "2025-01-01").select("burned")` → 12 monthly images; `.max()` per year gives the same per-pixel burned flag tgbs_rs's `_burned_fraction` builds from MCD64A1 (`burned`, 500 m).
- `get_vnp22q2(site, 2025, 2025, ["NumCycles", "MidGreenup_1", "MidGreenup_2"])` → one image whose bands carry those exact names, day-of-year int16, so tgbs_rs's `PHENOLOGY_BANDS` export runs unchanged.
- Requested dates or years outside the record raise `ValueError` (same validators as the MODIS builders).

## Acceptance criteria
- [ ] Constants hold the three collection IDs and the band map → `test_viirs_continuity_constants`
- [ ] Burned builder wires collection, bands and `burned` (mocked); `add_modis_burned_band` default behaviour unchanged → existing MODIS tests still pass
- [ ] Synthetic Burn_Date/QA codes give burned 1 / 0 / masked as expected → `ee` test (orchestrator runs)
- [ ] VNP22Q2 date band → MCD12Q2-named int16 day-of-year, fill masked → mocked + `ee` test
- [ ] `firms_counts(..., source="noaa20")` uses the LANCE collection and native 375 m scale; `source="modis"` unchanged → mocked
- [ ] One real-data `slow` test per product returns plausible ranges (orchestrator runs, with the user's yes)
- [ ] `uv run pytest -q -m "not ee"` passes; `factory-check` PASS; CI green

## tgbs_rs changes (orchestrator's PR, after the eetools release)
1. Repin eetools to the new tag (`pyproject.toml`, README pin, `uv.lock`).
2. `jobs/fire.py` `_burned_fraction`: add `MCD64A1_LAST` (last full MCD64A1 year); for `year > MCD64A1_LAST`, `image_for_year` reads `get_viirs_burned_area_collection(...).select("burned")` instead. Same `max()`, `mean()` reducer, 500 m scale, `burned_frac` column.
3. `jobs/fire.py` FIRMS: for years after MODIS FIRMS ends, `firms_counts(..., source="noaa20", scale=375)`. Note in method notes that counts change resolution (375 m vs 1 km pixel-days), so they are not comparable across the cutover.
4. `jobs/rainfall.py`: bump `MCD12Q2_LAST` to 2025 (EE now has the 2025 product year); add `VNP22Q2_LAST = 2025`; years in `(MCD12Q2_LAST, VNP22Q2_LAST]` call `get_vnp22q2(..., PHENOLOGY_BANDS)` and append to the same table. Today the two ranges end together, so no rows change. Add a `source` column (`MCD12Q2` / `VNP22Q2`) to `mcd12q2_phenology.csv`. Add a method-notes line: "VNP22Q2 used for years after MCD12Q2; definitions differ (curvature vs amplitude thresholds, calendar-year data cycles), ~1 day at mid-greenup in single-season cropland, ~4 days in savanna". Read `MidGreenup_1` only where both products report one cycle.
5. `datasets.py`: register `NASA/VIIRS/002/VNP64A1`, `NASA/VIIRS/002/VNP22Q2`, `NASA/LANCE/NOAA20_VIIRS/C2` with their attribution; method notes / workbook text name the VIIRS source where it is used.

## Decisions from the interview
- MODIS kept for years it covers; VIIRS only for years it lacks → issue comment 2026-12-04.
- Extend `sensors/viirs/` and `sensors/firms/`, no parallel modules → orchestrator brief.
- Spec approved 2026-12-04; Q2a (MCD12Q2 names), Q3a (`source` keyword, keep nominal + high), Q4 (reuse `add_modis_burned_band`), Q5 (tgbs_rs list as above).
- Probe 2026-12-04 + catalog: VNP64A1 `Burn_Date` masked when unburned, QA = 3 on valid land (same bits as MCD64A1). VNP22Q2 has no cycle-count band; dates are uint16, masked when absent, values fit days since 2000-01-01 (2022 product: 8053–8432 → DOY 18–397); map Onset_Greenness_Increase→Greenup, Date_Mid_Greenup_Phase→MidGreenup, Onset_Greenness_Maximum→Maturity, Date_Mid_Senescence_Phase→MidGreendown, Onset_Greenness_Decrease→Senescence, Onset_Greenness_Minimum→Dormancy (no Peak). NOAA-20 `confidence` 0 low / 1 nominal / 2 high, and non-detections read 0 unmasked, so `fire` = confidence ≥ 1, masked where `Bright_ti4` is masked.
- 2026-12-04 Q1a/Q2 (build): `NumCycles` derived from valid MidGreenup (0–2). The epoch decision (0-based days since 2000-01-01) was **superseded**: the VIIRS GLSP User Guide C2, Table 1, gives DOY = raw − 366·(year − 2000), and the old rule read 17 days late in 2022 (probe-78b: paired Iowa median +18). Real-data check: Iowa box, |median paired VIIRS − MODIS MidGreenup_1| ≤ 7 days. NumCycles documented as calendar-year data cycles.
