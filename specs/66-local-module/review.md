# Review: local-raster companion module behind a `local` extra (#66)

Sources: codex review · simplifier · factory-check bloat (no WARN lines; RESULT: PASS)

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex | src/eetools/local.py:82 | `astype(int)` wraps `uint64` codes ≥ 2**63 to negative keys | high (repro) | act | integer dtypes are counted uncast; float input still cast after the finite filter. `review: keep integer codes uncast in frequency_histogram` |
| 2 | codex | src/eetools/local.py:69 | non-integer class codes (`1`, `1.9`) collide on `int(c)` and overwrite | high (repro) | skip | class codes are integers by contract; the approved spec validates only shape ("Nothing else is validated"). Float arrays carry only NaN nodata in the tgbs_rs callers |
| 3 | simplifier | src/eetools/local.py:11-16 | single-use `_Transform` Protocol | med | skip | keeps `pixel_area` typed without importing rasterio; `Any` would hide misuse. Costs 6 lines of the budget overrun |
| 4 | simplifier | src/eetools/local.py:59-66 | mask/shape handling could be a step shorter | low | skip-silent | correct as written |
| 5 | simplifier | src/eetools/local.py:36 | `float(...)` redundant | low | skip | keeps a float return for int transforms (tested) |
| 6 | simplifier | tests/test_local.py:20 | `str`/`Path` parametrization beyond spec | low | skip-silent | spec allows `str \| os.PathLike` |
| 7 | simplifier | README.md | table row + install line vs "one line" | low | skip-silent | matches the `notebook` extra's style |
| 8 | simplifier | pyproject.toml:78 | confirm the `rasterio.*` mypy override is needed | med | skip | needed: rasterio 1.4.4 ships no `py.typed` |

Sensitivity: `sensitivity.py --base main -- uv run pytest -q tests/test_local.py` → SENSITIVE; new uint64 test → SENSITIVE.
Real-data check: n/a (new library module; no analysis/figure output changes; tgbs_rs identity is checked in the follow-up PR).

Rounds: 1/2 · Final factory-check: see PR
Unresolved: none
