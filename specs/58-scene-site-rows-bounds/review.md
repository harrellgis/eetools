# Review: scene_site_rows reduces only the regions each scene covers (#58)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex review | src/eetools/zonal.py:604 | A buffer of `scale` metres may not cover one reduction pixel in a distorted `crs` (e.g. EPSG:6933 at high latitude), so a region whose only overlap is a sub-pixel `footprint_frac` could be dropped | medium (data integrity) | act | user chose `buffer(2 * scale)` (covers EPSG:6933 to ~±77°) → `review: widen region filter to 2 pixels` |
| 2 | simplifier | tests/test_zonal.py:440 | Mock test checks plumbing only, not the buffer's effect | high | skip | by design: row identity is verified by the synthetic `ee` tests and the live main-vs-branch diff |

Sensitivity: `sensitivity.py -- uv run pytest -q tests/test_zonal.py -m "not ee" -k reduces_only` → SENSITIVE.
Factory-check bloat: no WARN lines.
Live checks: pending (approved; commands in questions.md, script `/var/folders/lq/7zmylls52_x6kpcbwqd90t0h0000gn/T/compare58.py`).

Rounds: 1/2 · Final factory-check: RESULT: PASS (`--snapshots`, 1 snapshot file unchanged)
Unresolved: none (live checks pending)
