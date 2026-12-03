# Review: vectors.geodataframe_to_features (#75)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex | src/eetools/vectors.py:72 | `id_property` uniqueness checked on raw values; `42` and `"42"` both emit `system:index="42"` | high (concrete repro) | act | `review: check id_property uniqueness on the emitted string ids` + test |
| 2 | codex | src/eetools/vectors.py:174 | With a projected `crs`, `GeometryCollection` members are built by the EE client without `proj` (`ee/geometry.py:134`) | med | skip | GeometryCollection rows are outside the spec; the EE client limitation affects `ee.Geometry(..., proj=...)` for any caller. Noted in the PR body |
| 3 | quick check (task 1) | src/eetools/vectors.py:121 | C901 complexity 11 > 10 when validation was inlined | high | act | kept `_validate_feature_gdf` helper (single caller, exists for C901) |
| 4 | simplifier | src/eetools/vectors.py:130 | double reproject: `_read_vector_gdf` already gives EPSG:4326 | low | skip | no-op `to_crs`; the spec asks for delegation |
| 5 | simplifier | src/eetools/vectors.py:63 | helper's empty/no-CRS checks repeat `_read_vector_gdf` | med | skip | different messages (no path to name); the plan accepts this |
| 6 | simplifier | tests/test_vectors_gdf.py | spec names `tests/test_vectors.py`; tests are in a new file | med | skip | `test_vectors.py` is module-marked `ee`, so CI would skip them; the plan records this |
| 7 | simplifier | tests/test_vectors_gdf.py:97 | duplicates are checked on the whole gdf, including rows with skipped geometries | low | skip-silent | matches the plan |
| 8 | simplifier | src/eetools/vectors.py:116 | `vector_file_to_features` docstring trimmed | high | skip-silent | allowed by AGENTS.md (trim when next edited) |

Sensitivity: `sensitivity.py --base main -- uv run pytest -q tests/test_vectors_gdf.py` → SENSITIVE.
Real-data check: n/a (library conversion; no `## Real data` in AGENTS.md; no live EE).
Rounds: 1/2 · Final factory-check: `RESULT: PASS` (`--snapshots`)
Unresolved: none
