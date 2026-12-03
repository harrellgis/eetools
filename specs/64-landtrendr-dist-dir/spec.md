# Spec: LandTrendr: pass dist_dir through to the output parsers (#64)

## Goal
`get_segment_data` and `get_change_map` default `dist_dir` to −1 (greenness). A run segmented on BSI (or any `LANDTRENDR_DIST_DIR` +1 index) parses inverted unless the caller remembers `dist_dir=1`. Carry the segmentation index's orientation from the collection builder through the LandTrendr output, so the parsers get it right by default.

## Scope
- In:
  - `build_landtrendr_collection` sets a `dist_dir` property (the value `_segmentation_band` already uses) on the returned collection.
  - `run_landtrendr` copies `dist_dir` from the collection onto the output image (so `run_landtrendr_from_aoi` gets it too).
  - `get_segment_data` / `get_change_map`: `dist_dir: int | None = None`. `None` reads the image's `dist_dir` property server-side, falling back to `DIST_DIR` (−1) when it is absent. An explicit int still wins.
  - Offline (mocked) tests; synthetic `ee` tests for the server-side resolution; `CHANGELOG.md` `[Unreleased]` entry; trimmed docstrings for the touched functions.
- Out:
  - `get_fitted_stack` (natural-signed FTV bands; no orientation involved).
  - Renaming or removing `DIST_DIR`, any change to `LANDTRENDR_DIST_DIR` values.
  - Version bump, tag, release.

## Behaviour
- `lt = run_landtrendr_from_aoi(aoi, 2008, 2017, segmentation_index="BSI")` → `lt.get("dist_dir") == 1` → `get_change_map(lt)` treats BSI rises as loss with no extra argument.
- Same with `segmentation_index="NBR"` → property −1 → identical output to today.
- A LandTrendr image built without the property (hand-built collection, older code) → falls back to −1, today's default.
- `get_segment_data(lt, dist_dir=-1)` on a BSI run → explicit value wins (today's behaviour for explicit callers).
- Public signatures stay compatible: every existing call still works; only the default's meaning becomes "from the run".

## Acceptance criteria
- [ ] `build_landtrendr_collection(..., segmentation_index="BSI")` carries `dist_dir=1`, NBR carries −1 → synthetic `ee` test (or mocked `_annual_lt_image`)
- [ ] `run_landtrendr` copies `dist_dir` onto its output → mocked test (no EE)
- [ ] `get_segment_data` with `dist_dir=None` uses the image property when present, −1 when absent, and an explicit int over both → synthetic `ee` test on a hand-built LandTrendr-shaped array image
- [ ] `uv run pytest -q -m "not ee"` passes; `factory-check` PASS
- [ ] Synthetic `ee` tier for the new tests passes (needs the user's yes; negligible EECU)
- [ ] CI green on the PR

## Decisions from the interview
- Mechanism → (open: Q1 in questions.md) image property carried from collection to output, vs. an `index=` argument on the parsers.
