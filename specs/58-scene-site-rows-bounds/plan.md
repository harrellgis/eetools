# Plan: scene_site_rows reduces only the regions each scene covers (#58)

Spec: `spec.md` · Budget: ~4 lines added under `src/` (tests and docs not counted)

## Reuse map
- `src/eetools/zonal.py:592 _per_image`: the only change site; `reduceRegions(collection=regions, ...)` gets the filtered regions.
- `src/eetools/zonal.py:631`: existing `footprint_frac > 0` filter stays as the exact row filter.
- `tests/test_zonal.py:537 test_scene_site_rows_live_fractions`: existing synthetic `ee` test covers row set and values (region `c` is outside both scenes, so it exercises the filter).
- `tests/conftest.py mock_ee` fixture (see `tests/test_io.py:68`): pattern for a mock test of the built graph.

## Tasks
### 1. Filter regions by the buffered scene bounds before reduceRegions
- Files: `src/eetools/zonal.py`, `tests/test_zonal.py`
- Reuse: as above; no new helper.
- Test first: mock test `test_scene_site_rows_reduces_only_regions_near_scene`: maps `_per_image` over a mock collection and asserts `reduceRegions` gets `collection=regions.filterBounds(image.geometry().bounds().buffer(scale))`, i.e. `filterBounds` is called with the buffered bounds (buffer arg == scale), and its result is the collection passed.
- Verify: `factory-check --quick` + `uv run pytest -q tests/test_zonal.py -m "not ee"`
- Est: ~3 src lines, ~30 test lines

## Live checks (after build, approved; orchestrator runs)
- Synthetic: `uv run --env-file ~/.config/eetools/ee.env pytest tests/test_zonal.py -m ee -k scene_site`
- Before/after: one scratch script, run from main checkout and from this worktree, rows diffed.

## Risks / open points
- Distorted reduction CRSs: a pixel can exceed `scale` on the ground; buffer widened to `2 * scale` after review.
