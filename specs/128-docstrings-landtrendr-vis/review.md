# Review: #128 docstrings, landtrendr/ and visualization/

Sources: `codex review --base main`, the `simplifier` subagent (fact retention, claims checked against code) and full `factory-check`.

Gates: `docstring_check.py` on both packages gives no output (15 before); `docstring_only.py main` exits 0.

| # | Source | Finding | Sev | Decision | Outcome |
|---|---|---|---|---|---|
| 1 | codex | `dropped.md` copied whole old docstrings, including the wrong `get_segment_data` "row 0 = start year" | P3 | act | Rewritten as a short rationale-only log that points at git history. |
| 2 | simplifier | the +1 `dist_dir` case (bare-soil, burn indices) was lost | med | act | `get_segment_data` and `get_change_map` `dist_dir` now say to pass `LANDTRENDR_DIST_DIR[index]`, or outputs come out inverted. |
| 3 | simplifier | `build_landtrendr_collection` no longer said band 1 is the segmented band | med | act | Restored. |
| 4 | simplifier | `vis_params` module lost the dict key shapes and "not raw DN" | low-med | act | Restored within the 3-line module limit. |
| 5 | simplifier | `get_change_map`: `ValueError` and the `checked` flag were undocumented (also on main) | low | act | Raises entry and a `checked` note added. |
| 6-8 | simplifier | medoid rationale, private-helper one-liners, cosmetic module summary | low | skip | Rationale, logged in dropped.md. |

Correction (not a loss): `get_segment_data` row 0 is the detection year (start vertex year + 1), which matches `start_year.add(1)`. The old docstring said "start year".

Pre-existing behaviour found (not changed here): `build_annual_composite` / `build_landtrendr_collection` default `end_day="12-31"` with a half-open window, so 31 December is never included. Reported to the user as a possible follow-up.
