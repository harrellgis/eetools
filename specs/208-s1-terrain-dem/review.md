# Review: normalize_terrain — sensor azimuth from platformHeading, optional custom DEM (#208)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex review | — | no actionable defects | — | — | — |
| 2 | simplifier | preprocessing.py:101 | comment says the re-attach is for the footprint; it is now needed for `platformHeading` (speckle filter keeps only `system:time_start`) | med | act | review: docstring and comment |
| 3 | simplifier | terrain.py:34 | `_sensor_azimuth` single caller | low | skip | tested directly by the spec's azimuth criterion |
| 4 | simplifier | constants.py:477 | `S1_HEADING_PROPERTY` uncommented | low | skip-silent | |
| 5 | simplifier | tests:~120 | hard-coded outside point | low | skip | 36.81° E is ~1.1 km east of the fixture point (36.8° E), outside the ±100 m plane box |
| 6 | factory-check | terrain.py:41-53 | `normalize_terrain` prose 4 lines (max 3) | high | act | warnings from #204 kept, shortened to 2 lines |

Sensitivity: `sensitivity.py --base main -- uv run pytest -q -p no:cacheprovider -m "not ee" tests/test_sentinel1_terrain.py` → SENSITIVE.
Live EE (user's yes, 2026-12-15), `pytest -m ee tests/test_sentinel1_terrain.py`: first run 13 passed, 1 failed (Innsbruck descending side-on gap 0.27 → 0.64 dB, limit +0.2); after the limit change 14 passed.
Azimuth sweep (side-on gap before → after): asc 0.43 → 0.57 at heading − 90, 1.80 at +20° (≈ 0.33.0); desc −0.27 → −0.64, −2.97 at +20°. Facing/away gap 8.4–8.6 → 1.4 dB either way.
Footprint range-line edges vs heading − 90: Innsbruck asc 255.1–255.9 vs 255.4; Brakenhurst asc 257.8 vs 258.0; Brakenhurst desc 102.3 vs 102.0; Innsbruck desc 98.7–99.8 vs 104.6.
Decision (user): keep heading − 90, side-on limit +0.5 dB.

Rounds: 1/2 · Final factory-check: RESULT: PASS
Unresolved: none
