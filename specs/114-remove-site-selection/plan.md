# Plan: remove site_selection from eetools and release v0.17.0 (#114)

Port step 4 of harrellgis/tgbs_rs#115 (spec: tgbs_rs `specs/115-site-selection-port/spec.md`). Small path (chore).

**Goal:** eetools v0.17.0 has no site selection; tgbs_rs pins v0.17.0; the open site-selection issues live on tgbs_rs.
**Acceptance:**
- [ ] `grep -rn "site_selection" src tests` matches nothing except prose pointing at tgbs_rs (`sensors/assets.py` stays per the spec)
- [ ] eetools `factory-check` passes; the test count drops by exactly the 213 ported tests
- [ ] tgbs_rs pinned to v0.17.0 passes `factory-check`
- [ ] the 30 listed issues are on tgbs_rs

## Tasks
### 1. eetools PR
- Delete `src/eetools/site_selection/`, its 8 test files, the 13 diagnostics tests in `tests/test_plots.py`, `docs/subpackages/site_selection.md`, `examples/site_selection_handoff.ipynb`, and `visualization/plots.py` L249–742.
- Delete the 99 constants in `moved_constants.txt` from `constants.py` (34 shared stay); drop the 3 re-exports in `workflows.py`.
- README: site-selection section and layout lines → one pointer to tgbs_rs; AGENTS.md: drop the `site_selection/` entry.
- `__version__ = "0.17.0"`; CHANGELOG `[0.17.0]` **Removed** entry (move to `tgbs_rs.site_selection`; old pins keep working).
### 2. Tag `v0.17.0` on main after merge; push the tag.
### 3. tgbs_rs PR: pin v0.17.0, refresh `uv.lock`, `factory-check`.
### 4. `gh issue transfer` #61, #80–#106, #108 → tgbs_rs; tick tracker steps 4 and 6.
