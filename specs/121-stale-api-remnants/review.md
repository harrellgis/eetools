# Review: remove stale API remnants (#121)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex review | (all) | No findings; in-repo callers match the new signatures | high | skip | nothing to act on |
| 2 | Claude (build check) | landtrendr/outputs.py:204, workflows.py:349 | Codex rewrote two docstring bodies beyond the task and dropped facts (why the raw LandTrendr row can't be flattened; clip/export-region advice) | high | act | restored the facts within the 3-line docstring limit, in task 1 commit 110c487 |
| 3 | simplifier | workflows.py:356 | Trimmed docstring no longer names the opt-in layers | med | act | `layers` arg points to `BASELINE_EXTRA_LAYER_NAMES` (c3f52bb) |
| 4 | simplifier | AGENTS.md:29 | Guidance omits that the default set is `DEFAULT_INDICES` | med | act | one clause added (c3f52bb) |
| 5 | simplifier | CHANGELOG.md:13 | Old marker labels not stated for upgraders | med | act | "(markers were ...)" added (c3f52bb) |

Test sensitivity: with the three src files reverted, 5 tests fail (marker labels, both required-dates cases, and `aoi=` TypeError on both baseline functions). They pass with the change. `get_fitted_stack` has no new test because removing an unused parameter has no behaviour to pin.

Rounds: 1/2 · Final factory-check: RESULT: PASS
Unresolved: none
