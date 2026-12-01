# Plan: DW / Satellite Embedding loaders: optional validation; year-based embedding check (#131)

Spec: `spec.md` · Budget: ~70 lines added (code + tests + changelog)

## Reuse map
- `src/eetools/utils.py:167 validate_collection_year_range`: the embedding validator delegates to it (it already raises on reversed years and on years outside the record).
- `src/eetools/sensors/dynamicworld/preprocessing.py:74`: the only call site of the DW validator; wrap in `if validate:`.
- `src/eetools/sensors/satellite_embedding/preprocessing.py:7,69`: the validator to re-implement and its only call site.
- `tests/test_palsar.py:17`: test pattern: `patch.object(module, "ee")` + `patch.object(module, "validate_collection_year_range")`, then assert on the call.
- `typing.cast` around `getInfo()` (AGENTS.md EE convention).

## Tasks
### 1. DW: `validate` keyword
- Files: `src/eetools/sensors/dynamicworld/preprocessing.py`, `tests/test_dynamicworld.py`
- Change: `validate: bool = True` after `cover_types`; `if validate: validate_dynamic_world_date_range(...)`. Args line in docstring; Raises line notes the date check runs only when `validate`.
- Test first: `test_get_dynamic_world_collection_validate_flag` (parametrized True/False): patch `ee` and `validate_dynamic_world_date_range`; assert called once / not called.
- Verify: `factory-check --quick` + `uv run pytest -q tests/test_dynamicworld.py -m "not ee"`
- Est: ~20 lines

### 2. Embedding: `validate` keyword + year-based validator + changelog
- Files: `src/eetools/sensors/satellite_embedding/preprocessing.py`, `tests/test_satellite_embedding.py`, `CHANGELOG.md`
- Change:
  - `validate_satellite_embedding_date_range` (same signature): `start_year, end_year = cast(list[int], ee.List([start_date.get("year"), end_date.advance(-1, "day").get("year")]).getInfo())`, then `validate_collection_year_range(SATELLITE_EMBEDDING_COLLECTION, aoi, start_year, end_year, "Satellite Embedding imagery")`. Docstring says years are compared (end exclusive), so the latest year's `[Y-01-01, Y+1-01-01)` passes.
  - Loader: `validate: bool = True`; `if validate:` around the call; Args line.
  - `CHANGELOG.md` `[Unreleased]`: Added (`validate` on both loaders), Fixed (embedding latest-year false rejection; mid-year windows now pass and return empty).
- Tests first:
  - `test_get_satellite_embedding_collection_validate_flag` (True/False): patch `ee` + the validator; called once / not called.
  - `test_embedding_validator_checks_years`: patch `ee` (List().getInfo → `[2025, 2025]`) + `validate_collection_year_range`; assert `end_date.advance` called with `(-1, "day")` and the year validator called with `(SATELLITE_EMBEDDING_COLLECTION, aoi, 2025, 2025, "Satellite Embedding imagery")`.
- Verify: `factory-check --quick` + `uv run pytest -q tests/test_satellite_embedding.py -m "not ee"`
- Est: ~50 lines

## Risks / open points
- The year arithmetic (`end - 1 day` → year) runs server-side, so the offline test checks wiring, not the date math. A live check (`[2025-01-01, 2026-01-01)` passes; `[2026-01-01, 2027-01-01)` raises) costs a handful of cheap `getInfo` calls. Not run without your OK.
- Researcher subagent skipped: the change is two call sites plus one helper, already mapped above.
