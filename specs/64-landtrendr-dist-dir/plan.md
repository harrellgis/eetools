# Plan: LandTrendr: pass dist_dir through to the output parsers (#64)

Spec: `spec.md` · Budget: ~22 lines added under `src/` (tests and docs not counted)

## Reuse map
- `src/eetools/constants.py:634` `LANDTRENDR_DEFAULT_DIST_DIR`, `:635` `LANDTRENDR_DIST_DIR`: the per-index orientation; add `LANDTRENDR_DIST_DIR_PROPERTY = "dist_dir"` beside them (property name shared by collection, segmentation and outputs).
- `src/eetools/landtrendr/collection.py:105` the `LANDTRENDR_DIST_DIR.get(index, LANDTRENDR_DEFAULT_DIST_DIR)` lookup in `_segmentation_band`: reuse the same lookup for the collection property (no new helper unless both call sites share it in one line).
- `src/eetools/landtrendr/collection.py:24` `DIST_DIR`: fallback when the property is absent.
- `src/eetools/landtrendr/outputs.py:20` `get_segment_data`, `:105` `get_change_map` (already forwards `dist_dir` to `get_segment_data`).
- `tests/conftest.py:118` `ee_session`, `:144` `first_value`: synthetic EE tests.

## Tasks
### 1. Carry dist_dir from the collection onto the LandTrendr output
- Files: `src/eetools/constants.py`, `src/eetools/landtrendr/collection.py`, `src/eetools/landtrendr/segmentation.py`, `tests/test_landtrendr.py`
- Change: `build_landtrendr_collection` returns `ee.ImageCollection(...).sort(...).set(LANDTRENDR_DIST_DIR_PROPERTY, <lookup>)` (wrapped in `ee.ImageCollection`). `run_landtrendr` returns `ee.Image(lt.copyProperties(annual_collection, [LANDTRENDR_DIST_DIR_PROPERTY]))`.
- Test first:
  - pure: monkeypatch `collection.ee` (MagicMock) and `collection.build_annual_composite` / `_segmentation_band` / `_natural_index`; assert the collection is `.set("dist_dir", 1)` for BSI and `-1` for NBR.
  - pure: monkeypatch `segmentation.ee`; assert `copyProperties(annual_collection, ["dist_dir"])` is called on the LandTrendr output.
  - `ee`: `build_landtrendr_collection` with `build_annual_composite` monkeypatched to a constant common-band image → `.get("dist_dir").getInfo() == 1` for BSI.
  - `ee`: `run_landtrendr` with `ee.Algorithms.TemporalSegmentation.LandTrendr` monkeypatched to return a constant image → property copied when present; absent (`None`) when the collection lacks it.
- Verify: `factory-check --quick` + `uv run pytest -q tests/test_landtrendr.py -m "not ee"`
- Est: ~6 lines

### 2. Parsers default to the run's dist_dir
- Files: `src/eetools/landtrendr/outputs.py`, `tests/test_landtrendr.py`, `CHANGELOG.md`
- Change: `get_segment_data(lt, dist_dir: int | None = None)` and `get_change_map(..., dist_dir: int | None = None)`. A private `_resolve_dist_dir(lt, dist_dir)` returns `dist_dir` if given, else `ee.Number(ee.Algorithms.If(lt.get(PROP), lt.get(PROP), DIST_DIR))`. Trim the touched docstrings to one line per Arg. CHANGELOG `[Unreleased]` → `### Changed` entry.
- Test first:
  - pure: `_resolve_dist_dir(lt_mock, 1) == 1` and `lt_mock.get` not called; with `None`, `ee.Algorithms.If` (monkeypatched) is called with `lt.get("dist_dir")` and `DIST_DIR`.
  - `ee`: hand-built LandTrendr-shaped image (`ee.Image(ee.Array(4 × 3))` as 'LandTrendr', constant 'rmse') → `get_segment_data` magnitude row sign: property 1 → loss-positive kept; property absent → −1; explicit `dist_dir=-1` overrides property 1.
- Verify: `factory-check --quick` + `uv run pytest -q tests/test_landtrendr.py -m "not ee"`
- Est: ~14 lines

## Risks / open points
- `copyProperties` / `If` on a missing property: behaviour is server-side and only the `ee` tests prove it. Running them needs the user's yes (Q2 of the spec gate, asked again before ship).
- Sensitivity: the pure mock tests carry the sensitivity check; the `ee` tests skip locally.
