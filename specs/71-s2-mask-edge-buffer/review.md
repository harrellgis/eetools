# Review: Buffer S2 cloud/shadow/water mask edges before compositing (#71)

Sources: codex review · simplifier · factory-check bloat (all PASS, no WARN)

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex | src/eetools/sensors/sentinel/masking.py:289 | `focalMax` can fill a masked (missing-score) `cloudmask` pixel with 0 from clear neighbours, so the buffered mask admits it | med | act | data integrity: re-apply the original `cloudmask` mask to the dilated band; synthetic `ee` test added |
| 2 | simplifier | tests/test_sentinel_cloud_mask.py:21,103,215 | new section-banner comments | high | act | file had none |
| 3 | simplifier | tests/test_sentinel_cloud_filter.py:52 | file outside plan | med | skip | forced: exact-kwargs assertion must include the forwarded `cloud_buffer_m`; noted in PR |
| 4 | simplifier | src/eetools/sensors/sentinel/masking.py:76-95 | docstring rewrite made `Raises` vaguer | low | act | restore original wording, add only the buffer lines |
| 5 | simplifier | src/eetools/sensors/sentinel/preprocessing.py:111 | `water_buffer_m` check inline, not in validator | low | skip | single use, as planned |
| 6 | simplifier | tests/test_sentinel_cloud_mask.py:109 | one test branches on 0 vs >0 | low | act | split into two tests while editing for #1 |
| 7 | simplifier | tests/test_sentinel_cloud_mask.py:160 | `ee` test uses a half-plane edge, not a single pixel | low | skip | meets the criterion's intent (within vs beyond radius) |

Sensitivity: `sensitivity.py --base main -- uv run pytest -q -m "not ee" tests/test_sentinel_cloud_mask.py tests/test_sentinel_cloud_filter.py` → SENSITIVE.
Real-data check: none (no `## Real data` in AGENTS.md; live EE needs the user's yes).
Fixes: 485eec2 (#1, #2, #4, #6).

Rounds: 1/2 · Final factory-check: RESULT: PASS (gates, bloat, snapshots)
Unresolved: the two synthetic `ee` tests are not yet run (awaiting approval)
