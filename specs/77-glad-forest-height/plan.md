# Plan: GLAD GLCLU2020 forest height 2000/2020 (#77)

Spec: `spec.md` · Budget: ~30 lines added under `src/` (tests and docs not counted)

## Reuse map
- `src/eetools/sensors/canopy_height/preprocessing.py:165 get_eth_canopy_height_2020`: pattern to copy: loop over (asset, name), `ee.Image(asset).select([CANOPY_HEIGHT_SOURCE_BAND], [name])`, `ee.Image.cat`, clip if `aoi`.
- `src/eetools/constants.py:419 CANOPY_HEIGHT_SOURCE_BAND` (`"b1"`): the source band; don't add a new constant.
- `src/eetools/constants.py:430 ECHOSAT_BAND_TEMPLATE` naming (`canopy_height_<year>`): follow the same names, but write the GLAD band names as constants (`GLAD_FOREST_HEIGHT_BANDS` or literals in the function) rather than reusing an ECHOSAT constant.
- `tests/test_canopy_height.py:35 mock_ee`, `:326 test_get_eth_canopy_height_masks_nodata_and_names_bands`: mocked-test pattern. `:360 test_glad_code_mask_synthetic` (patch `chm_mod.ee` + `first_value`): synthetic `ee` test pattern. `:374 test_eth_and_glad_real_forest_point`: slow test pattern (Aberdare point 36.62, -0.40).

## Tasks
### 1. `get_glad_forest_height` with docs
- Files: `src/eetools/constants.py`, `src/eetools/sensors/canopy_height/preprocessing.py`, `tests/test_canopy_height.py`, `README.md`, `docs/subpackages/sensors.md`, `CHANGELOG.md`
- Reuse: as above.
- Test first: `test_glad_forest_height_constants`; mocked `test_get_glad_forest_height_bands_and_change` (both assets, select `b1` → names, change = 2020 `.toInt16()` subtract 2000 `.toInt16()`, renamed `canopy_height_change`, clip only with aoi); `ee` `test_glad_forest_height_change_synthetic` (5→12 gives 7, 12→0 gives −12); `ee`+`slow` real point test.
- Verify: `factory-check --quick` + `uv run pytest -q -m "not ee" tests/test_canopy_height.py`
- Est: ~30 lines

## Risks / open points
- `ee`/`slow` tests can only be run by the orchestrator, with the user's yes.
