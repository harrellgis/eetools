# Plan: Buffer S2 cloud/shadow/water mask edges before compositing (#71)

Spec: `spec.md` · Budget: ~35 lines added under `src/` (tests and docs not counted)

## Reuse map
- `src/eetools/sensors/sentinel/masking.py:74 validate_s2_cloud_mask_args`: add the negative-buffer check here (new `cloud_buffer_m=0` param), so it runs before any graph.
- `src/eetools/sensors/sentinel/masking.py:270 build_cloudfree_s2sr_col`: insert one `.map(buffer)` between `add_*_mask` and `apply_cld_shdw_mask`, only when `cloud_buffer_m > 0`.
- `src/eetools/sensors/sentinel/masking.py:258 add_cld_shdw_mask`: the existing `focalMax(..., units="meters")` pattern.
- `src/eetools/sensors/sentinel/preprocessing.py:76 get_s2_sr_collection`: forward `cloud_buffer_m`; erode `non_water_mask` with `focalMin(water_buffer_m, units="meters")` when > 0, then reuse `apply_water_mask`.
- `tests/test_sentinel_cloud_mask.py`: mock patterns (`patch.object(masking, ...)`); `tests/conftest.py:144 first_value` + `ee_session` for the synthetic test.

## Tasks
### 1. Cloud buffer (both methods) + validation
- Files: `src/eetools/sensors/sentinel/masking.py`, `src/eetools/sensors/sentinel/preprocessing.py` (forward `cloud_buffer_m` only), `tests/test_sentinel_cloud_mask.py`
- Add public `buffer_cloud_mask(image, buffer_m)`: replaces the `cloudmask` band with `focalMax(buffer_m, units="meters")` (`addBands(..., overwrite=True)`, wrapped in `ee.Image`). `build_cloudfree_s2sr_col(..., cloud_buffer_m=0)` maps it only when > 0. `validate_s2_cloud_mask_args(..., cloud_buffer_m=0)` raises `ValueError` if negative (for either method).
- Test first: mock tests that buffer 0 never calls `buffer_cloud_mask`; > 0 maps it for both methods; negative raises before any graph; `get_s2_sr_collection` forwards `cloud_buffer_m`. One `@pytest.mark.ee` test: a 0/1 synthetic `cloudmask` (e.g. 1 only west of a longitude) buffered by N m flags a pixel within N m on the clear side and not one beyond it.
- Verify: `factory-check --quick` + `uv run pytest -q -m "not ee" tests/test_sentinel_cloud_mask.py`
- Est: ~22 lines

### 2. Water buffer
- Files: `src/eetools/sensors/sentinel/preprocessing.py`, `tests/test_sentinel_cloud_mask.py`
- `get_s2_sr_collection(..., water_buffer_m=0)`: negative → `ValueError` before the date check; when > 0 and water masking on, `non_water_mask = non_water_mask.focalMin(water_buffer_m, units="meters")`.
- Test first: mock test that `focalMin` is called with `(N, units="meters")` when > 0 and not at 0; negative raises before `validate_s2_sr_date_range`.
- Verify: `factory-check --quick` + `uv run pytest -q -m "not ee" tests/test_sentinel_cloud_mask.py`
- Est: ~12 lines

## Risks / open points
- The `ee` test needs the user's yes to run (asked after the build).
