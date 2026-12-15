# Spec: normalize_terrain — sensor azimuth from platformHeading, optional custom DEM (#208)

## Goal
`normalize_terrain` (0.33.0) points the slope correction about 20° away from the satellite, which adds a
0.5–0.7 dB per 10° artefact on side-on slopes, and it can only use the Copernicus 30 m DEM. Take the
azimuth from the scene's heading and let callers pass their own elevation (e.g. a LiDAR DTM).

## Scope
- In: `normalize_terrain(image, elevation=None)`; azimuth = `(platformHeading − 90) mod 360`.
- In: `get_s1_grd_collection(..., terrain_elevation=None)`, last parameter, passed through.
- In: `S1_HEADING_PROPERTY = "platformHeading"` in `constants.py`; docstrings; CHANGELOG entry.
- Out: resampling or smoothing the caller's DEM (their choice of resolution); a fallback azimuth; left-looking sensors; any change to the maths in `_terrain_correction_db`; a release (separate step, user's yes).

## Behaviour
- Azimuth: `ee.Number(image.get(S1_HEADING_PROPERTY)).subtract(90).mod(360)`, then `+360` and `mod 360` again so a negative heading gives a positive angle. Heading −12.0 → 258.0; heading −168.0 or 192.0 → 102.0. Missing property → Earth Engine raises.
- `elevation=None` → Copernicus GLO-30, as today. Otherwise `get_terrain(elevation=elevation, add_elevation=False)`. Pixels without slope from it (outside the DEM, its edge pixels) come out masked.
- Builder: `terrain_elevation` given while `apply_terrain_normalization` is False → `ValueError` before any EE call. Otherwise `normalize_terrain(..., elevation=terrain_elevation)`.
- Flag off: the graph is unchanged.

## Acceptance criteria
- [x] Pure: builder passes `terrain_elevation` to `normalize_terrain`; `ValueError` without the flag → `tests/test_sentinel1_terrain.py`
- [x] `ee` synthetic: azimuth from heading −12.0 is 258.0, from 192.0 and −168.0 is 102.0 (±1e-9)
- [x] `ee` synthetic: with a constant-angle scene (θ 39°, heading set so the azimuth is 103°) and a tilted-plane `elevation` (15° slope facing 103°), the correction equals T1's "facing" row, −1.503 ± 0.02 dB; outside the plane's footprint the output is masked
- [x] T1 (existing table) passes unchanged
- [x] `slow`, Innsbruck, both passes: existing T3 passes, plus: on 10–30° slopes whose aspect is within 30° of `azimuth ± 90°` (side-on), `|gap_after| ≤ |gap_before| + 0.5 dB` between the two side-on groups. This fails on 0.33.0 (measured growth 1.4 dB ascending, 2.7 dB descending)
- [x] CHANGELOG notes that 0.33.0 gamma0 changes on side-on slopes
- [x] `uv run pytest -q -m "not ee"` and `factory-check` pass; live EE tiers run once with the user's yes

## Decisions from the interview
- Extend eetools rather than keep the correction only in the client script → user, 2026-12-15.
- Azimuth source → `platformHeading − 90`, from the evidence in #208 (19–26° error at 7 site/pass pairs; 258° removes the side-on artefact at the LiDAR site).
- Side-on limit +0.2 → +0.5 dB → user, 2026-12-15, after the live run: heading − 90 grew the gap by 0.14 (asc) and 0.37 dB (desc). The ±30° aspect groups at Innsbruck are not symmetric about the side-on direction, so some real correction is expected; footprint range edges match heading − 90 within 1° in 3 of 4 scenes.
