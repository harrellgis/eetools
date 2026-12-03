# Plan: vectors.geodataframe_to_features (#75)

Spec: `spec.md` · Budget: ~45 lines added under `src/` (tests and docs not counted)

## Reuse map
- `src/eetools/vectors.py:41 _to_ee_property`: property coercion, reuse as is.
- `src/eetools/vectors.py:121-141` (`vector_file_to_features` loop): move into the new function; `vector_file_to_features` becomes read + delegate.
- `src/eetools/vectors.py:15 _read_vector_gdf`: keeps the file path's empty/no-CRS messages; the new function does its own checks (no path to name).
- `ee/geometry.py:36` `Geometry(geo_json, proj=None, geodesic=None)`: pass `proj=crs`, `geodesic=geodesic` (None = EE default).
- `ee/feature.py:70-90`: `system:index` set via the properties dict.
- Offline mock pattern: `patch.object(vectors, "ee")` as in `tests/test_firms.py:26`.

## Tasks
### 1. Add `geodataframe_to_features` and delegate `vector_file_to_features` to it
- Files: `src/eetools/vectors.py`, `tests/test_vectors_gdf.py` (new), `CHANGELOG.md`
- Reuse: `_to_ee_property`, the existing loop, the mock pattern.
- Behaviour details:
  - Checks: empty gdf, `crs is None`, `id_property` not a column, duplicate `id_property` values (whole gdf) → `ValueError`. No valid geometries → `ValueError("No valid geometries found.")` (generic; no test asserts the old file-name wording).
  - `crs=None` → `to_crs("EPSG:4326")`, `ee.Geometry(mapping(geom), proj=None, geodesic=geodesic)`; `crs` given → `to_crs(crs)`, `proj=crs`.
  - `keep_properties=False` with `id_property` → properties `{id_property: value, "system:index": str(value)}`.
  - `vector_file_to_features` → `geodataframe_to_features(_read_vector_gdf(path, layer), keep_properties=keep_properties)`.
- Test first, in new `tests/test_vectors_gdf.py` (unmarked, so CI runs it; `test_vectors.py` is module-marked `ee`), with `patch.object(vectors, "ee")`:
  - properties coerced (numpy int, NaN → None), null/empty geometry skipped, order kept;
  - `crs="EPSG:32736"`, `geodesic=False` reach `ee.Geometry` as kwargs, and coordinates are in metres; default reprojects to 4326;
  - `id_property` sets `system:index` as str and keeps the column, also with `keep_properties=False`;
  - `ValueError` for empty gdf, no CRS, all geometries empty, missing id column, duplicate ids.
- Verify: `factory-check --quick` + `uv run pytest -q tests/test_vectors_gdf.py`
- Est: ~45 src lines

## Risks / open points
- `vector_file_to_features` no-valid-geometry message loses the file name (no test asserts it). Accepted.
