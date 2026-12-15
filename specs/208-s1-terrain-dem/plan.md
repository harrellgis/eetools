# Plan: normalize_terrain — sensor azimuth from platformHeading, optional custom DEM (#208)

Spec: `spec.md` · Budget: ~25 lines added under `src/` (tests and docs not counted)

## Reuse map
- `src/eetools/sensors/sentinel1/terrain.py:34 normalize_terrain`: change the azimuth source and add `elevation`; `_terrain_correction_db` unchanged.
- `src/eetools/sensors/dem/preprocessing.py:31 get_terrain(aoi, elevation, add_elevation)`: already takes `elevation`; pass it through.
- `src/eetools/sensors/sentinel1/preprocessing.py:40 get_s1_grd_collection`: add `terrain_elevation` last; the call at line 97.
- `src/eetools/constants.py:476 S1_ANGLE_BAND`: put `S1_HEADING_PROPERTY` next to it.
- `tests/test_sentinel1_terrain.py:12 _build`: mock builder harness for the pure tests; `first_value` and `point` fixtures (`tests/conftest.py:144`) for synthetic EE tests; T3 at line 98 for the side-on check.

## Tasks
### 1. Azimuth from heading, `elevation` and `terrain_elevation`
- Files: `src/eetools/constants.py`, `src/eetools/sensors/sentinel1/terrain.py`, `src/eetools/sensors/sentinel1/preprocessing.py`, `tests/test_sentinel1_terrain.py`
- Reuse: `get_terrain(elevation=...)`, `_build`, `first_value`
- Test first: pure — `terrain_elevation` reaches `normalize_terrain(..., elevation=...)`; `ValueError` without the flag; flag-off tests unchanged. `ee` — azimuth 258.0 / 102.0 / 102.0 from headings −12, 192, −168; tilted-plane elevation gives −1.503 ± 0.02 dB and is masked outside the plane.
- Verify: `factory-check --quick` + `uv run pytest -q -m "not ee" tests/test_sentinel1_terrain.py`
- Est: ~25 src lines

### 2. Side-on check at Innsbruck, CHANGELOG, docs
- Files: `tests/test_sentinel1_terrain.py`, `CHANGELOG.md`, `docs/subpackages/sensors.md`
- Reuse: T3's collection and statistics
- Test first: side-on groups (aspect within 30° of azimuth ± 90°, azimuth from the scene's heading) on 10–30° slopes: `|gap_after| ≤ |gap_before| + 0.2`
- Verify: `factory-check --quick`; live `slow` run only with the user's yes
- Est: 0 src lines

## Risks / open points
- The azimuth helper is computed from the image property, so the synthetic EE tests must set `platformHeading` on constant images.
- Researcher subagent skipped: the reuse map comes from reading these files earlier in the session.
