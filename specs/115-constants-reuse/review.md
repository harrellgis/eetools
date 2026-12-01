# Review: use constants.py values where they are typed again (#115)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex review | (all) | No findings: values, band order and public defaults are preserved | high | skip | nothing to act on |
| 2 | simplifier | sensors/esa/preprocessing.py:48 | Mask expression reflowed to 5 lines by the formatter | high | skip | formatter output |
| 3 | simplifier | (diff) | Budget overrun: ~40 added / 33 removed vs ~15 / ~25 planned | high | skip | import lines and formatter wraps only |
| 4 | simplifier | io.py:93,315 | `int(DEFAULT_MAX_PIXELS)` matches `zonal.py:201` usage | high | skip-silent | correct as is |
| 5 | factory-check | constants.py:78,157 vs sensors/indices.py:1264 | R0801 duplicate index lists | high | skip | pre-existing; line numbers moved by the new S2 constant only |

Tests: none added (value-identical refactor), so the mutation check doesn't apply. Existing `-m "not ee"` suite passes.

Rounds: 1/2 · Final factory-check: RESULT: PASS with bloat warnings (fix each, or justify it in review.md)
Unresolved: none
