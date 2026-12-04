# Spec: Buffer S2 cloud/shadow/water mask edges before compositing (#71)

## Goal
Residual haze/shadow just outside the Cloud Score+ mask, and river edges just outside the
water mask, leak into every downstream S2 product. Add opt-in edge buffers that dilate the
cloud mask and the water mask by N metres, so callers can drop those fringes.

## Scope
- In: `cloud_buffer_m` on `build_cloudfree_s2sr_col` and `get_s2_sr_collection`; `water_buffer_m` on `get_s2_sr_collection`.
- In: validation (negative buffer → `ValueError`, raised before any graph is built).
- Out: Landsat, HLS and other sensors (same pattern could follow later).
- Out: changing any default: both buffers default to 0, so existing composites are unchanged.
- Out: changing the s2cloudless built-in morphology (`ERODE_RADIUS_M`, `BUFFER_M`).
- Out: a distance-to-cloud QA band (dropped in the issue in favour of this).

## Behaviour
- `cloud_buffer_m > 0`: the `cloudmask` band (1 = exclude) is dilated with
  `focalMax(cloud_buffer_m, units="meters")` before `apply_cld_shdw_mask`, for either
  `cloud_mask` method. For s2cloudless this is on top of its built-in 50 m buffer.
  No `reproject` (the metre kernel keeps the distance at any computation scale).
- `water_buffer_m > 0`: the `non_water` mask is eroded with
  `focalMin(water_buffer_m, units="meters")`, i.e. water grows by N m, before it is applied.
  Ignored when `apply_water_masking=False`.
- `0` (default): no focal op is added; the graph is identical to today's.
- Example: `get_s2_sr_collection(aoi, s, e, cloud_buffer_m=100, water_buffer_m=30)` masks
  every pixel within 100 m of a flagged cloud pixel in the same scene, and within 30 m of water.

## Acceptance criteria
- [ ] Buffer 0 adds no `focalMax`/`focalMin` call → pure mock test in `tests/test_sentinel_cloud_mask.py`
- [ ] Buffer > 0 passes the radius and `units="meters"` to the focal op, for both methods → mock test
- [ ] `get_s2_sr_collection` forwards `cloud_buffer_m` and applies `water_buffer_m` → mock test
- [ ] Negative buffer raises `ValueError` before any EE call → pure test
- [ ] On a synthetic image, a single flagged pixel with a buffer masks its neighbours within the radius and keeps a pixel beyond it → `@pytest.mark.ee` test (run only with the user's yes)
- [ ] `uv run pytest -q -m "not ee"` and `factory-check` pass

## Decisions from the interview
- Parameters → two opt-in params, `cloud_buffer_m` and `water_buffer_m`, both default 0.
- s2cloudless → `cloud_buffer_m` applies to both methods, on top of its built-in 50 m.
- Projection → `focalMax`/`focalMin` in metres, no `reproject`.
- Shadow → covered by buffering `cloudmask`; no shadow projection added.
- Live EE → one synthetic `ee` test; ask to run it after the build.
