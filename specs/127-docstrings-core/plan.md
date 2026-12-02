# Plan: Docstrings: core modules (#127)

Small path (chore, docstrings only). Budget: net negative lines; no code lines change.

**Goal:** bring the docstrings in `io.py`, `utils.py`, `zonal.py`, `compositing.py`, `workflows.py`, `thresholding.py` and `_config.py` to the factory format (`conventions/python.md`). Public functions get a one-line summary, at most 2 more prose lines, one line per `Args:` entry (wrapped once at most) and a one-line `Returns:`. Private functions get one line or none. Module docstrings are at most 3 lines.

**Acceptance:**
- `docstring_check.py` reports nothing for these files (45 findings at the start, 0 in `constants.py`, whose comments are out of scope).
- `docstring_only.py main` exits 0, meaning no code change.
- `factory-check` passes.
- No caller-relevant fact is silently lost. Any sentence dropped as rationale is listed in `specs/127-docstrings-core/dropped.md` with its function, so the review and PR can check it.

## Re-verified against main (14452d8)
Findings per file: io 13, workflows 17, zonal 5, compositing 4, utils 3, thresholding 2, _config 1. Docstrings already trimmed by #115–#120 are mostly clean.

## Tasks
### 1. io, utils, zonal, thresholding, _config (24 findings)
### 2. workflows, compositing (21 findings)
Each task: verify with `docstring_check.py <files>` (empty), `docstring_only.py main` (exit 0) and `factory-check --quick`.
