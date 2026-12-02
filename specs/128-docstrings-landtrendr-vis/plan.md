# Plan: Docstrings: landtrendr/ and visualization/ (#128)

Small path (chore, docstrings only). Budget: net negative lines; no code lines change.

**Goal:** factory-format docstrings in `src/eetools/landtrendr/` and `src/eetools/visualization/` (`conventions/python.md`).

**Acceptance:**
- `docstring_check.py` on every .py file in both packages reports nothing (15 findings at the start: landtrendr/collection 10, outputs 2, `__init__` 1; visualization/vis_params 2).
- `docstring_only.py main` exits 0.
- `factory-check` passes.
- Dropped rationale is logged in `specs/128-docstrings-landtrendr-vis/dropped.md`, and caller-relevant facts are kept (Args/Returns/Raises).
- The landtrendr invariants stay stated: the segmentation band is loss-positive (`DIST_DIR`), and the Roy harmonisation and run-parameter defaults come from `constants.py`.

## Tasks
### 1. All four files (one Codex run)
