# Review: io.py and workflows.py small cleanups (#116)

Sources: codex review · simplifier · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex review | (all) | No actionable regressions; ruff, black, mypy clean | high | skip | nothing to act on |
| 2 | factory-check + simplifier | src/eetools/workflows.py:52 | PLR0913: `_reduce_and_export` takes 10 args | high | skip | All 10 are the public functions' own parameters passed straight through; the simplifier found no shape that isn't more code (dataclass / kwargs bundle). A `noqa` would silence the rule, which the factory forbids, so it is justified here instead |
| 3 | simplifier | tests/test_workflows.py:169 | Call-site warning test covers only `run_site_timeseries`; seasonal path pinned by the mock `stacklevel=4` assertion | med | skip | Both call the same helper at the same depth; the seasonal wiring test asserts `stacklevel=4` |
| 4 | simplifier | src/eetools/io.py:268 | Could pass `description_prefix=None` and rely on the existing `file_prefix` fallback | low | skip-silent | equivalent, current form is explicit |
| 5 | simplifier | src/eetools/io.py:286 | `project_id` is now a dead parameter | low | skip | planned: kept for compatibility, documented; removal would need a deprecation decision |
| 6 | simplifier | tests/test_io.py | `functools.cache` isolation | high | skip | confirmed correct (autouse cache clear) |

Test sensitivity:
- Task 1: with `io.py` reverted (and the cache-clear fixture guarded), all 4 new io tests fail. They pass with the change.
- Task 2: the helper's `stacklevel` set back to 3 makes `test_run_site_timeseries_warns_at_call_site` fail.

Rounds: 1/2 · Final factory-check: RESULT: PASS with bloat warnings (fix each, or justify it in review.md). The one warning is #2, justified above.
Unresolved: none
