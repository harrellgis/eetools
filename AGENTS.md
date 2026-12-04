# eetools

Repo-specific rules for Claude Code and Codex. The global rules and Python conventions come from the software factory.

## What this is
`eetools`: reusable Google Earth Engine utilities for multi-sensor environmental remote sensing (masked collections, harmonised spectral indices, temporal reduction, zonal stats and site workflows, export, visualisation). It's a library, installed as a dependency by analysis projects (tgbs_rs, CERK client repos) and pinned by git tag. It isn't run standalone. Anything public may have callers outside this repo, so removing or renaming public API needs a deprecation decision.

## Commands
```bash
uv sync
uv run pytest -q -m "not ee"        # pure/mock tests: what CI runs
EE_PROJECT=<project> uv run pytest  # adds live EE tests (ask first: spends EECU)
uv run pytest -m "not slow"         # synthetic EE tests, skips real-dataset hits
factory-check                       # CI gates + bloat checks
uv run --with pdoc pdoc eetools     # browsable API reference from docstrings
```
- Earth Engine is authenticated once per machine (`earthengine authenticate`). In code, call `eetools.initialize(project=...)` before any EE operation. Functions that need the project read it via `get_project()` and accept a `project_id` override.
- Test markers: unmarked = pure/mock. `ee` = real `ee.*` graph-building, mostly on synthetic `ee.Image.constant` images checked against hand-computed values. `slow` = real datasets. The `ee_session` fixture (`tests/conftest.py`) initialises from `EE_PROJECT` / `GOOGLE_CLOUD_PROJECT` and skips (never fails) without a session.
- **Never run live EE** (`ee` tests, `getInfo` on real data, exports) without asking first.
- Releases: run the synthetic EE tier first (`uv run --env-file ~/.config/eetools/ee.env pytest -m "ee and not slow"`, ~4 min, negligible EECU), then bump `__version__`, add a `CHANGELOG.md` entry, tag `vX.Y.Z`. Downstream repos repin by tag.
- Repins: "repin <repo>" includes merging the repin PR. When it changes only the tag pin, README pin and `uv.lock`, and CI, `factory-check` and tests all pass, merge it (`gh pr merge <PR> --merge`) and delete the branch without asking again. If it needs code changes or anything fails, stop and ask.
- Monthly: run the real-data tier (`uv run --env-file ~/.config/eetools/ee.env pytest -m slow -rs`, ~3 min) to catch catalogue drift (moved collections, renamed bands, changed scale factors). Report skips separately: a test that skips on an empty collection may be hiding a moved dataset.
- Both runs still need the user's yes each time. Mask the project ID in any output you show.

## Architecture
Single package `eetools` under `src/`. Two subpackages carry their own invariants. **Read the matching file before editing there:**
- `sensors/` → [`docs/subpackages/sensors.md`](docs/subpackages/sensors.md): one module per sensor (`masking.py` + `preprocessing.py` → `get_<sensor>_collection`), the deviations for SAR, pre-classified, vector, climatology and static products, texture, the S2 cloud-mask choice, ECHOSAT.
- `landtrendr/`: a method subpackage, not a sensor. It fuses the Landsat builders into a one-image-per-year, Roy-harmonised medoid series, runs `ee.Algorithms.TemporalSegmentation.LandTrendr`, and parses the array-image outputs. The segmentation band must be **loss-positive** (NBR/NDVI/NDMI × −1, tracked by `DIST_DIR`). Run-param defaults and Roy coefficients live in `constants.py`.

## Conventions that differ from the factory defaults
- **All collection IDs, band names, band maps, scale factors, offsets and mask thresholds live in `constants.py`.** Never hardcode them in sensor modules. Each sensor's `*_BAND_MAP` (`{"nir": ..., "red": ...}`) drives the generic index functions, so indices stay sensor-agnostic.
- Add new indices as generic functions in `sensors/indices.py` and register them in `INDEX_REGISTRY` with a domain. `calc_indices` resolves indices by name or domain; add to `DEFAULT_INDICES` only if it belongs in the default set.
- Water masks: `build_non_water_mask` uses fixed spectral thresholds. For a per-scene split of a bimodal band, use `thresholding.edge_otsu_threshold` (Canny defaults are in the band's units; set `fallback` per index).
- Public functions keep Google-style `Args:`/`Returns:` (the factory format: one line per parameter, no essay). Existing longer docstrings are trimmed when a function is next edited, not in bulk.
- Export filenames come from per-image date/year properties: preserve `system:time_start` via `copyProperties` in every new map function.

## Earth Engine conventions
These apply to any repo that writes `ee.*` code (tgbs_rs points here).
- **Parameter names:** use one name per kind of object.
  | Object | Name |
  |---|---|
  | `ee.ImageCollection` | `collection` |
  | list of band names | `bands: list[str]` (never `band_names`) |
  | single band name | `band_name: str` |
  | `ee.FeatureCollection` of regions | `regions_fc` |
  | site boundary `ee.FeatureCollection` | `sites_fc` |

  When joining two collections, qualify with an index: `bands_1`, `bands_2`.
- **Typing `getInfo()`:** it returns `Any | None`. Where the value is known to be non-None, wrap it in `typing.cast(<type>, ...)` with a short comment. Don't weaken mypy globally.
- **Concrete return types:** `.set()` / `.copyProperties()` return a base `Element`. Wrap in `ee.Image(...)` (etc.) before returning from an `-> ee.Image` function.
- **Stub gaps** (e.g. `addBands` accepting a list) get one `# type: ignore[<code>]` with the reason.

## Gotchas (Earth Engine)
- **Everything is lazy and server-side.** Nothing executes until `.getInfo()` or an export. Never call `.getInfo()` inside `.map()`.
- Use `ee.batch.Export.*` in Python. Always pass `scale`. Add `tileScale=4` to large `reduceRegion` calls. `maxPixels` defaults to `DEFAULT_MAX_PIXELS` (1e13).
- `reproject()` is expensive: only at the very end of a pipeline (`utils.resample_pixel_resolution`).
- `normalizedDifference` masks pixels with any negative input and names its output `'nd'`. Always `.rename(...)`, and use `.expression(...)` when negatives are valid.
- kNDVI: prefer a data-estimated σ (`calc_kndvi_est_sigma`, `calc_kndvi_temp_est_sigma`) over the fixed `SIGMA` constant for time series.
- Server-side types (`ee.Number`, `ee.String`, `ee.Dictionary`) need `.getInfo()` to read into Python. Primitives wrap automatically.

## Context
- Issues: `gh issue list` (the backlog lives there). Specs: `specs/`. Branches: `feat/<issue>-<slug>`, `fix/…`, `chore/…`. The user merges.
- Vault (`vault` skill, repo id `eetools`): `context/projects/eetools/eetools-context.md`, decisions in `context/decisions/eetools-decisions.md`.
- Not the Natural State fork: that is a separate repo (`ns_gee_utils`). Never copy client material between them.
