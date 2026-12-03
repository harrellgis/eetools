# Spec: vectors.geodataframe_to_features (#75)

## Goal
`vector_file_to_features` only takes a path, so tgbs_rs (`sites.to_feature_collection` via `gdf.to_json`) and client notebooks build site FeatureCollections from in-memory GeoDataFrames by hand. Add `vectors.geodataframe_to_features` so callers convert a GeoDataFrame directly, with the same property coercion as the file reader.

## Scope
- In:
  - `geodataframe_to_features(gdf, id_property=None, crs=None, geodesic=None, keep_properties=True) -> ee.FeatureCollection` in `src/eetools/vectors.py`.
  - `vector_file_to_features` reuses it after reading the file (behaviour unchanged).
  - Offline (mocked `ee`) tests in `tests/test_vectors.py`; `CHANGELOG.md` entry under `[Unreleased]`.
- Out:
  - Column subsetting/renaming (callers slice the GeoDataFrame, or use `fc_select_properties`).
  - Changes to the other readers (`vector_file_to_ee_geometry`, `merge_vector_files`, site builders).
  - Large-GeoDataFrame handling (upload to an asset, payload-size limits).
  - tgbs_rs migration (separate issue there); version bump, tag, release; live EE tests.

## Behaviour
- Validation as the file reader: empty `gdf` → `ValueError`; `gdf.crs is None` → `ValueError`; null/empty geometries are skipped; none left → `ValueError`.
- `crs=None` → reproject to EPSG:4326, `ee.Geometry(geojson)` (EE default geodesic). `crs="EPSG:32736"` → reproject to that CRS and build `ee.Geometry(geojson, proj=crs, geodesic=geodesic)`.
- `geodesic=None` → EE's default for the projection; `True`/`False` passed through as `geodesic`.
- `keep_properties=True` → non-geometry columns become properties via `_to_ee_property`; `False` → geometry only (plus the id column, see below).
- `id_property="site_id"` → each feature's `system:index` is `str(row["site_id"])`; the column also stays a property. Missing column or duplicate values → `ValueError`. `None` → EE's default ids.
- Example: `geodataframe_to_features(sites[["site_id", "geometry"]], id_property="site_id")` → one feature per site, `system:index` = site_id, property `site_id`.

## Acceptance criteria
- [ ] Properties coerced, null/empty geometries skipped, file order kept → mocked test
- [ ] Empty gdf, missing CRS, no valid geometry, missing/duplicate `id_property` raise `ValueError` → tests
- [ ] `crs`/`geodesic` reach `ee.Geometry` as `proj`/`geodesic`; default path reprojects to EPSG:4326 → mocked test
- [ ] `id_property` sets `system:index` → mocked test
- [ ] Existing `vector_file_to_features` tests unchanged; `uv run pytest -q -m "not ee"` passes; `factory-check` PASS
- [ ] CI green on the PR

## Decisions from the interview
- `id_property` → values become `system:index` (str); column kept as property; missing/duplicate → `ValueError`.
- `crs` → `None` = EPSG:4326; given = reproject and pass as `proj`.
- `keep_properties` added; `vector_file_to_features` delegates to the new function.
- Tests → offline mocks only; no live EE.
- Release → CHANGELOG `[Unreleased]` only.
