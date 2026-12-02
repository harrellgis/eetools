# Review: #125 unused constants

| # | Source | Finding | Confidence | Decision | Reason / fix |
|---|---|---|---|---|---|
| 1 | codex review | The HLS migration needs `HLS_COMMON_BANDS`, since there is no `HLS_BANDS` | medium (docs) | act | CHANGELOG names each sensor's base-band constant |
| 2 | codex review | `LANDTRENDR_DIST_DIR` holds only the positive overrides, so it is not a drop-in replacement for the tuple | medium (data integrity) | act | CHANGELOG gives `LANDTRENDR_DIST_DIR.get(index, LANDTRENDR_DEFAULT_DIST_DIR)` |
| 3 | factory-check | `RESULT: PASS`, no bloat warnings (the earlier R0801 index-list duplicate is gone) | | | |

The simplifier was not run (mechanical deletion). One test was deleted: it only cross-checked the removed lists against each other.
