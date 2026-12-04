# Spec: GLAD GLCLU2020 forest height 2000/2020 (#77)

## Goal
tgbs_rs wants 20-year canopy height-change context for E/F. GLAD GLCLU2020 (Potapov et al. 2022, 30 m, GEDI-calibrated, CC BY 4.0) maps forest height for 2000 and 2020 with one model, so the two years can be compared, unlike differencing ETH against GLAD 2019. Add a builder next to the other canopy height baselines.

## Scope
- In:
  - `GLAD_FOREST_HEIGHT_2000`, `GLAD_FOREST_HEIGHT_2020` (`projects/glad/GLCLU2020/Forest_height_<year>`) in `constants.py`, with a provenance comment (probe 2026-12-04: single images, band `b1`, uint8 metres, 0 = below 3 m / non-forest / water, no no-data code).
  - `get_glad_forest_height(aoi=None) -> ee.Image` in `sensors/canopy_height/preprocessing.py` (siblings are not re-exported, so neither is this).
  - Mocked tests in `tests/test_canopy_height.py`; one synthetic `ee` test of the difference band; one `slow` real-point test.
  - README canopy-height section, `docs/subpackages/sensors.md` note, `CHANGELOG.md` `[Unreleased]`.
- Out:
  - The source's `Forest_height_netgain` / `_netloss` and forest extent/type layers.
  - Any masking (the probe found no no-data or water code; water reads 0).
  - `pin_projection` (single images keep their native ~30 m projection).
  - Data-register (`canopy_height_asset_info`) integration; time-series collection layout.
  - Version bump, tag, release; tgbs_rs repin.

## Behaviour
- Returns three bands:
  - `canopy_height_2000`, `canopy_height_2020`: `b1` of each asset, metres (uint8, 0 or 3–~30).
  - `canopy_height_change`: `canopy_height_2020 − canopy_height_2000`, cast to signed int16, computed in the function.
- 0 is kept (below 3 m, non-forest or water), so a change of ±h where one year is 0 means the pixel crossed the 3 m floor. Documented in the docstring.
- `aoi` given → the image is clipped to it.
- Example: `get_glad_forest_height(site).select("canopy_height_change")` → 20-year change in metres (negative = loss).

## Acceptance criteria
- [ ] Constants match the asset IDs → `test_glad_forest_height_constants`
- [ ] Both assets loaded, `b1` renamed to `canopy_height_2000/2020`, change band named and int16, clip wired → mocked test
- [ ] Synthetic constants 5 (2000) and 12 (2020) give change 7, and 12 / 0 give −12 (signed) → `ee` test (orchestrator runs)
- [ ] Real forest point returns heights in 0–60 for both years and change = 2020 − 2000 → `slow` test (orchestrator runs, with the user's yes)
- [ ] `uv run pytest -q -m "not ee"` passes; `factory-check` PASS; CI green

## Decisions from the interview
- Asset facts → from the user-approved probe (2026-12-04): single IMAGEs, `b1`, uint8, ~27.8 m nominal, water = 0.
- API → one function returning both years (2a).
- Difference → third band, 2020 − 2000, signed, computed inside the function (name: `canopy_height_change`).
- Zero → kept as non-forest; no masking.
- Docs → README + `sensors.md` say within-product 2000 vs 2020 differences are valid; CHANGELOG `[Unreleased]` only.
