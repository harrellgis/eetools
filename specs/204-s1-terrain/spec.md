# Spec: Radiometric terrain normalisation for Sentinel-1 (#204)

## Goal
Earth Engine's Sentinel-1 GRD is only geometrically terrain-corrected, so slopes facing the
sensor look brighter than flat ground. Add the volume-scattering correction of Vollrath et al.
(2020) as an opt-in step, and mask layover and shadow.

## Scope
- In: `sensors/sentinel1/terrain.py` with `normalize_terrain(image)` and `_terrain_correction_db(theta, slope, aspect, sensor_azimuth)`.
- In: `get_s1_grd_collection(..., apply_terrain_normalization=False)`, added as the last parameter.
- In: `S1_ANGLE_BAND` in `constants.py`; docs and CHANGELOG.
- Out: surface-scattering model, custom DEM, layover buffer, other speckle filters, extra border-noise masking.
- Out: any change to default output. The timescan builders take a collection, so they need no change.

## Behaviour
- `normalize_terrain`: σ0 dB bands plus `angle` in; the same bands as γ0 dB out, without `angle`. Image properties are kept. Works for any polarisation, not only VV/VH.
- Maths (degrees in, dB out), checked against the authors' code (ESA-PhiLab/radiometric-slope-correction):
  - `sensor_azimuth` = scene mean of `ee.Terrain.aspect(angle)` at 1000 m; it points towards the sensor
  - `α_r = atan(tan(slope) · cos(sensor_azimuth − aspect))`, positive when facing the sensor
  - `correction = −10·log10(cos θ) + 10·log10(tan(90−θ) / tan(90−θ+α_r))`
  - masked where `α_r ≥ θ` (layover) or `α_r ≤ −(90−θ)` (shadow)
- Slope and aspect come from `get_terrain()` (Copernicus DEM). Flat ground has no aspect; it is treated as 0, which has no effect because the slope is 0.
- Builder order: edge mask → speckle filter → terrain. Two points the issue doesn't cover:
  - `angle` skips the edge mask and speckle filter, so the azimuth comes from the original band.
  - The speckle filter keeps only `system:time_start`, so the scene footprint is lost. The filtered bands are added back onto the source image before the terrain step.
- If the azimuth can't be computed, Earth Engine raises. There is no fallback to 0.
- Flag off: the graph is the same as today's.

## Acceptance criteria
- [x] T1 (`ee`, synthetic): the issue's six-row table (θ = 39°, azimuth 103°) within ±0.01 dB, two rows masked → `tests/test_sentinel1_terrain.py`
- [x] T2 (`slow`): flag on, a real scene returns exactly `VV` and `VH`, with `system:time_start` set
- [x] T3 (`slow`): one scene per orbit pass over a 20 km box at Innsbruck, August 2016, flag off and on
  - on 10–30° slopes, the mean VV gap between east- and west-facing pixels falls by at least half, **measured on pixels valid in both images**, so masking alone can't pass it
  - on slopes under 5°, at least 99% of previously valid pixels stay valid
  - an empty collection fails; it doesn't skip
- [x] T4: existing Sentinel-1 tests pass unchanged → checked offline instead: the flag-off graph is identical to `main`; their `ee` tests were not run live
- [x] T5 (pure, runs in CI): flag off never calls the terrain step or selects `angle`; flag on calls it last, with the unfiltered `angle`
- [x] The docstring says: output is γ0, so don't mix it with σ0 in one series; the correction is partial; ascending and descending stay separate; results are unreliable near the layover and shadow limits, which depend on the incidence angle
- [x] `uv run pytest -q -m "not ee"` and `factory-check` pass

## Decisions
- Method, API, order and exclusions → as in issue #204.
- "Facing slopes above about 35° come out too low" → reworded. The limit moves with the incidence angle: a 25° facing slope gets −7.6 dB at θ = 30° and −2.9 dB at θ = 45°. Away slopes are over-brightened too (+9 dB at 40°, θ = 39°).
- T3 box → centred at 47.35° N, 11.45° E, about 10 km north-northeast of Innsbruck. No descending scene in August 2016 covers a 20 km box centred on the city (ASF catalogue).
- Live Earth Engine → T1–T3 run once after the build, only with the user's yes.
