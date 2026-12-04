# Spec: computePixels fetch for small per-site pulls (#68)

## Goal
Batch GCS exports (`export_image_to_gcs`) queue a task and write to a bucket, which is slow for small,
interactive per-site pulls. Add `io.fetch_pixels`, a synchronous fetch built on `ee.data.computePixels`
that returns the pixels in memory, on the same grid an export would use.

## Scope
- In: one public function `fetch_pixels` in `src/eetools/io.py`, reusing the export's grid and nodata helpers.
- In: two return formats: a NumPy structured array (default) or GeoTIFF bytes.
- Out: any change to `export_image_to_gcs` or other batch exports.
- Out: tiling/splitting regions too big for one request (EE's computePixels limits: 48 MB, 32768 px a side). EE's own error surfaces.
- Out: tgbs_rs adoption (user decision, issue comment 2026-12-04).
- Out: `visualizationOptions`, PNG/JPEG formats, retries.

## Behaviour
```python
fetch_pixels(
    image, region, *,
    scale=None, crs="EPSG:4326", crs_transform=None,   # exactly one of scale / crs_transform
    bands=None,                                        # list[str]; None = all bands
    dtype="float32", nodata=None,                      # as export_image_to_gcs
    file_format="NUMPY_NDARRAY",                       # or "GEO_TIFF"
) -> numpy.ndarray | bytes
```
- Grid: one `getInfo()` reads the region's bounds in `crs`.
  - `scale`: origin snapped outward to multiples of `scale` (same as `snapped_transform`).
  - `crs_transform` (north-up `[sx, 0, tx, 0, -sy, ty]`): origin snapped outward onto that transform's lattice, so pixels align with an export using the same transform.
  - Width/height: the snapped grid covering the bounds (`_grid_shape`).
- Pixels: `image.clip(region).unmask(nodata, sameFootprint=False)` cast to `dtype`, so masked pixels and pixels outside the region polygon read as `nodata` (defaults as in `export_image_to_gcs`: -32768 / 0 / 65535 / -9999).
- `bands` selects bands before fetching (`bandIds`).
- Returns: `NUMPY_NDARRAY` → structured array of shape `(height, width)`, one field per band; `GEO_TIFF` → `bytes`.
- Example: `fetch_pixels(ndvi, site_geom, scale=10, crs="EPSG:32737")` on a 1 km × 1 km site → `(100, 100)` array with field `"ndvi"`, NaN-free, `-9999` outside the site.
- Errors (`ValueError`, before any EE call): both or neither of `scale`/`crs_transform`; `crs_transform` not six numbers or not north-up (nonzero shear); unknown `dtype`; unknown `file_format`.

## Acceptance criteria
- [ ] `scale` path sends `grid` with `crsCode`, `affineTransform` (snapped origin) and `dimensions` matching `_grid_shape` → mock test in `tests/test_io.py`
- [ ] `crs_transform` path snaps the origin onto the given lattice (e.g. origin `tx=5`, `sx=10`, bounds xmin 23 → translateX 15) → pure/mock test
- [ ] `bands`, `file_format` and the unmask/cast are passed through; GEO_TIFF returns the bytes unchanged → mock test
- [ ] Each invalid input raises `ValueError` without calling `computePixels` → pure test
- [ ] On a synthetic constant image over a small UTM rectangle, the fetched array has the expected shape, value, and `nodata` outside a masked half → `@pytest.mark.ee` test (run only with the user's yes)
- [ ] `uv run pytest -q -m "not ee"` and `factory-check` pass; CHANGELOG Unreleased `Added` entry

## Decisions from the interview
- Standalone function only; tgbs_rs does not adopt it now (user, issue comment 2026-12-04).
- Batch exports unchanged (issue).
- Default return → NumPy structured array; GeoTIFF bytes via `file_format` (user, 2026-12-04).
- Outside the region polygon → clipped and filled with `nodata`, like `export_image_to_gcs` (user, 2026-12-04).
- Live EE → one synthetic `ee` test, run after the build with the user's yes (approved 2026-12-04).
