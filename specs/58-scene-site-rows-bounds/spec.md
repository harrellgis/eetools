# Spec: scene_site_rows reduces only the regions each scene covers (#58)

## Goal
`scene_site_rows._per_image` runs `reduceRegions` over every region for every scene, then drops
the pairs with zero footprint. With sites over several S2 tiles most pairs don't overlap, which
made per-scene NIRv tables cost 4–8+ EECU-h. Reduce each scene only over the regions near it,
with the output table unchanged.

## Scope
- In: `scene_site_rows` in `src/eetools/zonal.py` filters `regions` per scene before `reduceRegions`.
- In: tests in `tests/test_zonal.py`.
- Out: any change to columns, row set or values (user decision on the issue: `footprint_frac`
  and every other column stay identical). So the footprint band keeps its current
  `constant(1).clip(image.geometry())` construction; the clip-free footprint in the issue is dropped.
- Out: signature or docstring-contract changes to `scene_site_rows` / `export_scene_site_table`.
- Out: tgbs_rs repin (a later, separate PR per the issue decision).

## Behaviour
- Per scene: `regions.filterBounds(<scene filter geometry>)` replaces `regions` in `reduceRegions`.
- Scene filter geometry = `image.geometry().bounds().buffer(2 * scale)`:
  a cheap rectangle that contains every region with any pixel touching the footprint, so no
  row the old code kept (even a sub-pixel `footprint_frac`) can be dropped.
- The `footprint_frac > 0` filter stays, so pairs inside the rectangle but outside the footprint
  are still dropped as today.
- Example: 40 sites on 4 S2 tiles → each scene reduces ~10–15 sites instead of 40; same CSV.

## Acceptance criteria
- [ ] `reduceRegions` receives the bounds-filtered regions, not the full collection →
      mock test in `tests/test_zonal.py`
- [ ] Existing synthetic `ee` tests still pass (rows and values unchanged) →
      `uv run --env-file ~/.config/eetools/ee.env pytest tests/test_zonal.py -m ee -k scene_site` (user's yes)
- [ ] Live before/after on a small real S2 table: main vs branch rows identical (same row set,
      every column equal; floats within 1e-9) → comparison script, run by the orchestrator after the user's yes
- [ ] `uv run pytest -q -m "not ee"` and `factory-check` pass

## Decisions from the interview
- Output identity → binding (issue comment 2026-12-04): every column identical, verified live.
- Footprint band → unchanged (clip kept) to guarantee identical `footprint_frac`.
- Filter geometry → `image.geometry().bounds().buffer(scale)` (approved 2026-12-04), widened to
  `buffer(2 * scale)` after the Codex review (user, 2026-12-04: distorted CRSs).
- Live checks → synthetic tier + main-vs-branch comparison after the build (approved; orchestrator runs them).
