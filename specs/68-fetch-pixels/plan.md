# Plan: computePixels fetch for small per-site pulls (#68)

Spec: `spec.md` · Budget: ~50 lines added under `src/` (tests and docs not counted)

## Reuse map
- `src/eetools/io.py:546 snapped_transform`: pattern for the one bounds `getInfo()` (`ee.Geometry(region).bounds(1, ee.Projection(crs)).coordinates()`, `cast(list, ...)[0]`).
- `src/eetools/io.py:573 _transform_from_ring`: snapped transform for the `scale` path.
- `src/eetools/io.py:584 _grid_shape`: width/height of the grid covering the ring, for both paths.
- `src/eetools/io.py:632 _resolve_nodata`, `:638 _cast_image`: dtype validation, default nodata, cast.
- `src/eetools/io.py:704-712 export_image_to_gcs`: the same scale/crs_transform validation messages and `unmask(fill, sameFootprint=False)` then cast.
- `constants.GRID_SNAP_TOLERANCE_PX`: tolerance when snapping onto a `crs_transform` lattice.
- `tests/test_io.py:25 mock_ee`, `:687 test_snapped_transform_rounds_origin_outward`: mock pattern for the bounds ring; `:712` live-test pattern.
- `ee.data.computePixels` (installed `ee/data.py:876`): `{"expression", "fileFormat", "grid": {"dimensions": {"width","height"}, "affineTransform": {"scaleX","shearX","translateX","shearY","scaleY","translateY"}, "crsCode"}, "bandIds"}`.

## Tasks
### 1. `fetch_pixels` end to end
- Files: `src/eetools/io.py`, `tests/test_io.py`, `CHANGELOG.md`
- Reuse: all of the above. Place it after `export_image_to_gcs`. The `crs_transform` lattice snap may reuse `_transform_from_ring` by shifting the ring by the transform's origin (per axis if sx != sy is not needed: require square north-up pixels only if that keeps it shorter; spec says north-up).
- Test first (mock, in `tests/test_io.py`): grid dict for the scale path; lattice snap for the crs_transform path (tx=5, sx=10, xmin 23 → translateX 15); bandIds/fileFormat/unmask/cast passed through, GEO_TIFF bytes returned as-is; each invalid input raises `ValueError` with `computePixels` not called. Plus one `@pytest.mark.ee` test: constant image masked on half a small UTM rectangle → expected shape, value, and nodata on the masked half.
- Verify: `factory-check --quick` + `uv run pytest -q -m "not ee" tests/test_io.py -k fetch_pixels`
- Est: ~50 src lines, ~100 test lines

## Risks / open points
- The live `ee` test runs only after the build, via the orchestrator (approved 2026-12-04).
