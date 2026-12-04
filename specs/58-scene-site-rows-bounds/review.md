# Review: scene_site_rows reduces only the regions each scene covers (#58)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex review | src/eetools/zonal.py:604 | A buffer of `scale` metres may not cover one reduction pixel in a distorted `crs` (e.g. EPSG:6933 at high latitude), so a region whose only overlap is a sub-pixel `footprint_frac` could be dropped | medium (data integrity) | act | user chose `buffer(2 * scale)` (covers EPSG:6933 to ~±77°) → `review: widen region filter to 2 pixels` |
| 2 | simplifier | tests/test_zonal.py:440 | Mock test checks plumbing only, not the buffer's effect | high | skip | by design: row identity is verified by the synthetic `ee` tests and the live main-vs-branch diff |

Sensitivity: `sensitivity.py -- uv run pytest -q tests/test_zonal.py -m "not ee" -k reduces_only` → SENSITIVE.
Factory-check bloat: no WARN lines.
Live checks on a2dc078 (user-approved, orchestrator ran): synthetic `pytest tests/test_zonal.py -m ee -k scene_site` → 2 passed. Real S2 before/after (6 ~1 km squares across Kenyan S2 tiles, 20 days Mar 2023, NIRv, 10 m, EPSG:32737): main 32 rows, branch 32 rows, differences=0 (every column identical).

Rounds: 1/2 · Final factory-check: RESULT: PASS (`--snapshots`, 1 snapshot file unchanged)
Unresolved: none (live checks pending)
