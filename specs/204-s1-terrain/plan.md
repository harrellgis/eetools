# Plan: Radiometric terrain normalisation for Sentinel-1 (#204)

Spec: `spec.md` · Budget: ~70 lines added under `src/` (tests and docs not counted)

## Reuse map
- `src/eetools/sensors/dem/preprocessing.py:31 get_terrain`: slope and aspect in degrees, `add_elevation=False`.
- `src/eetools/utils.py:452 linear_to_db`: 10·log10 for the correction terms.
- `src/eetools/sensors/sentinel1/masking.py`: `mask_edges`, `apply_speckle_filter`, unchanged.
- `src/eetools/sensors/sentinel1/preprocessing.py:36 get_s1_grd_collection`: new last parameter.
- `tests/conftest.py:144 first_value`, `ee_session`; mock pattern in `tests/test_sentinel_cloud_mask.py:45`.

## Tasks
### 1. Correction and builder flag
- Files: `src/eetools/constants.py`, `src/eetools/sensors/sentinel1/terrain.py`, `src/eetools/sensors/sentinel1/preprocessing.py`, `tests/test_sentinel1_terrain.py`
- `S1_ANGLE_BAND = "angle"` beside the other `S1_*` constants.
- `_terrain_correction_db(theta, slope, aspect, sensor_azimuth)`: images in degrees in, one dB band out, masked at layover and shadow as in the spec.
- `normalize_terrain(image)`:
  - azimuth: `ee.Terrain.aspect` of the angle band, `reduceRegion` mean over that band's geometry at 1000 m. No `bestEffort`, no default for a null result.
  - terrain aspect is `unmask(0)`; slope is not unmasked.
  - every band except `angle` gets the correction. Return `image.addBands(corrected, overwrite=True)` with the original bands selected, so all image properties and the footprint survive.
- Builder, flag on only: map one function per source scene that applies the enabled edge and speckle steps to `select(pols)`, puts the result back with `addBands(filtered, overwrite=True)` on `select(pols + [S1_ANGLE_BAND])`, then calls `normalize_terrain`. Flag off: today's code path, untouched.
- Tests first: T1 (`ee`) and T5 (pure mocks: flag off never calls `normalize_terrain` or selects `angle`; flag on calls it last with the filtered bands on the source image, for each edge/speckle combination).
- Verify: `factory-check --quick` + `uv run pytest -q -m "not ee" tests/test_sentinel1_terrain.py`
- Est: ~70 lines

### 2. Real-scene tests and docs
- Files: `tests/test_sentinel1_terrain.py`, `docs/subpackages/sensors.md`, `CHANGELOG.md`
- T2 and T3 (`ee` + `slow`) as in the spec, with few `getInfo` calls. Docs: one or two sentences in the `sentinel1` part; CHANGELOG under Unreleased / Added.
- Verify: `factory-check --quick` + `uv run pytest -q --collect-only tests/test_sentinel1_terrain.py`
- Est: 0 lines in `src/`

## Risks / open points
- CI can't evaluate the maths: T1 needs an Earth Engine session. The approved live run covers it.
