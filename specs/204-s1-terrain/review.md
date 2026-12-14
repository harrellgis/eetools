# Review: Radiometric terrain normalisation for Sentinel-1 (#204)

Sources: codex review · codex spec check · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex review | `terrain.py:60` | Double-precision output can clash with the timescan's float placeholder | medium (correctness) | act | Cast to float; the real-scene test checks the band type and builds a timescan |
| 2 | codex spec | `terrain.py:27` | A pixel exactly on the shadow limit survives through rounding (+161 dB) | high (repro) | act | Small angular tolerance; a test row at each limit |
| 3 | codex spec | `test_sentinel1_terrain.py:121` | The flat-pixel check can pass if the footprint shrinks | medium (tests) | act | `unmask(0, False)` |
| 4 | simplifier + codex spec | `terrain.py:38` | Docstring doesn't say the limits depend on the incidence angle | high | act | Required by the spec |
| 5 | codex review + codex spec | `test_sentinel1_terrain.py:137` | `getInfo()` result indexed without `cast` | high | act | Repo convention |
| 6 | codex review | `terrain.py:48` | Arithmetic mean of bearings fails across north | medium | skip | Can't occur: S1 looks right on a near-polar orbit, so the bearing towards the sensor stays within about 98-262° at every latitude, passing through south. The reference code uses the same mean |
| 7 | codex review + codex spec | `terrain.py:55` | `slope` and `aspect` are literals | low | skip | `ee.Terrain` output names; `dem/preprocessing.py` and `workflows.py` use the same literals |
| 8 | simplifier | `test_sentinel1_terrain.py:140` | T2 has no test of its own | low | skip | Shares T3's scene to save Earth Engine calls |
| 9 | simplifier | `terrain.py:24` | `-elevation_angle` computed twice | low | skip-silent | Harmless |
