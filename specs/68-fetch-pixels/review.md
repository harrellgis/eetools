# Review: computePixels fetch for small per-site pulls (#68)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex | src/eetools/io.py:790 | `crs_transform` path snapped via `_transform_from_ring`, whose 10-decimal rounding moves fine (degree) grids off the supplied lattice and adds a column | high (concrete repro) | act | snap by whole-pixel offsets from `(tx, ty)`; `_transform_from_ring` reverted to main; regression test `test_fetch_pixels_transform_keeps_fine_lattice` (SENSITIVE) |
| 2 | simplifier | src/eetools/io.py:772-780 | validation beyond spec (isfinite, per-element isinstance) | med | act | dropped; kept `scale <= 0` (same check as `snapped_transform`, avoids a divide-by-zero after the `getInfo`) and `sx > 0, sy < 0` as part of north-up |
| 3 | simplifier | src/eetools/io.py:750 | docstring narrates / wordy `nodata` Arg | low | act | trimmed; kept the one-`getInfo` note (callers must know it is client-side) |
| 4 | simplifier | src/eetools/io.py:747 | return typed `Any`, spec says `ndarray \| bytes` | low | skip | `computePixels` is untyped `Any`; a numpy import only for the annotation adds nothing |
| 5 | simplifier | src/eetools/io.py:~792 | ring shift + mutating returned transform | med | skip | superseded by #1 (code replaced) |
| 6 | factory-check | src/eetools/io.py:736 | PLR0913 too many arguments (9 > 5) | high | skip | signature fixed by the approved spec; all keyword-only and mirrors `export_image_to_gcs` (which carries the same) |
| 7 | simplifier | tests/test_io.py | live test covers the scale path only | low | skip-silent | lattice path covered by mock tests |

Sensitivity: `sensitivity.py -- pytest -m "not ee" tests/test_io.py -k "fetch_pixels or snapped or grid"` → SENSITIVE (task 1); `-k fine_lattice` against the pre-fix code → SENSITIVE.
Real-data check: none (no `## Real data` in AGENTS.md; live EE test pending the orchestrator's run).
Budget: ~50 planned, 81 added / 3 removed under `src/` (docstring ~20 of those).

Rounds: 1/2 · Final factory-check: `RESULT: PASS with warnings` (only #6, justified); snapshots PASS
Unresolved: none
