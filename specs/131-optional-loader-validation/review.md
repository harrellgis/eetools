# Review: DW / Satellite Embedding loaders: optional validation (#131)

Sources: codex review · simplifier · factory-check bloat (no WARN lines)

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex | satellite_embedding/preprocessing.py:22 | Reversed or zero-length window within one year (`[2024-09-01, 2024-06-01)`) passes: both reduce to the same year. Old validator raised. | high (concrete repro) | act | read start/end millis in the same `getInfo`, raise if start >= end; regression test |
| 2 | codex | satellite_embedding/preprocessing.py:25 | `end - 1 day` drops a year for an end after midnight on 1 Jan (`2026-01-01T12:00Z`). | med (correctness) | act | use `advance(-1, "millisecond")`: last included instant |
| 3 | simplifier | satellite_embedding/preprocessing.py:41 | Trim dropped load-bearing guidance (multi-UTM tiles need reprojection; use whole 64-band stack only), not in sensors.md. | high | act | one line each restored in docstring |
| 4 | simplifier | dynamicworld/preprocessing.py:38 | Trim dropped "label band unstable per acquisition; composite probabilities"; cover_types Args vaguer. | high | act | one-line note restored; Args reworded |
| 5 | simplifier | satellite_embedding/preprocessing.py docstring | Jan 1 stamping / whole-year windows caveat only in CHANGELOG. | med | act | folded into the restored summary line |
| 6 | simplifier | tests/test_satellite_embedding.py:37 | Flag test also asserts the ImageCollection/filterDate chain. | med (tests) | act | chain assertions dropped |
| 7 | simplifier | tests/test_satellite_embedding.py:66 | Validator test restates implementation (ee.List args, get("year")). | med (tests) | act | kept advance + validator-call assertions only |
| 8 | simplifier | both loaders | `validate` is keyword-only. | low | skip | compatible with spec; prevents positional misuse after `cover_types` |

Mutation check: task commits: reverting the source change fails the new tests (DW 1 failed, embedding 4 failed). Review round: `start_ms >= end_ms` → `>` fails 1 test (equal dates); `-1 millisecond` → `-1 day` fails 2.
factory-check bloat after fixes: one docstring WARN (embedding loader prose 4 lines > 3), fixed by condensing to 2 lines; black reformat applied.

Rounds: 1/2 · Final factory-check: `RESULT: PASS`
Unresolved: none
