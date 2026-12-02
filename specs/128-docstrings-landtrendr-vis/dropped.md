# Dropped docstring text (#128)

The full pre-sweep docstrings are in git history (`git show f3a0fb0:src/eetools/landtrendr/collection.py`, etc.). They aren't copied here, because a second copy would conflict with the API: the old `get_segment_data` text called row 0 the "start year", but the code returns start vertex year + 1.

Removed as rationale (callers don't need it):
- `medoid_composite`: why the medoid is used (it returns real co-registered observations), and why an empty year becomes a fully masked image. Both are also in code comments.
- `_harmonize_oli_to_etm`: "no spectral step at the 2013 sensor boundary"; matches emaprlab LandTrendr.js.
- `_growing_season_range`: the southern-hemisphere framing of year-crossing seasons. The rule itself is kept in the public docstrings.
- Private helpers (`_prep_scene`, `_natural_index`, `_segmentation_band`, ...): reduced to one line. The red-edge "cannot compute from Landsat" Raises detail is gone from the private docstring; `resolve_index_names` still raises.
- `vis_params` module: the pointers to `S2_INDEX_BANDS` and `sensors/dem`, and the note that palettes are ported from the NIP Habitat Health Metric project.
- `landtrendr/__init__`: "method subpackage, not a sensor" (stated in AGENTS.md).
