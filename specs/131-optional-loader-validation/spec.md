# Spec: DW / Satellite Embedding loaders: optional validation; annual windows false-reject the latest year (#131)

## Goal
`get_dynamic_world_collection` and `get_satellite_embedding_collection` always validate their dates eagerly (~9 `getInfo` round trips per call), and the embedding check rejects the natural window for the latest year. Let callers that already checked their years skip validation, and make the embedding check year-based so `[Y-01-01, Y+1-01-01)` passes for the last year in the record. This unblocks tgbs_rs site selection (harrellgis/tgbs_rs#158) from using these loaders.

## Scope
- In:
  - `validate: bool = True` keyword on both loaders. `False` skips the check entirely (no `getInfo`).
  - `validate_satellite_embedding_date_range` (same name and signature) checks calendar years via `utils.validate_collection_year_range`: first year = year of `start_date`, last year = year of `end_date - 1 day` (end is exclusive). Both years are read in one `getInfo`.
  - Offline (mocked) tests; `CHANGELOG.md` entry under `[Unreleased]`.
- Out:
  - Dynamic World's check stays date-based. DW is near-daily, so a window ending after the last image really does run past the record; `validate=False` is the escape hatch.
  - Other sensors' loaders, `utils.validate_collection_date_range` itself, and any shared "validate" pattern across sensors.
  - Version bump, tag, release (done separately); tgbs_rs changes (proposed as a tgbs_rs issue).
  - Live EE tests.

## Behaviour
- `get_satellite_embedding_collection(aoi, "2025-01-01", "2026-01-01")` with 2025 the last record year → validates years 2025-2025 → passes (today it raises "Invalid start_date ... on/after the most recent ... date").
- `get_satellite_embedding_collection(aoi, "2026-01-01", "2027-01-01")` with 2025 the last year → raises `ValueError` "Years 2026-2026 fall outside the Satellite Embedding imagery record ...".
- `get_satellite_embedding_collection(aoi, s, e, validate=False)` and `get_dynamic_world_collection(aoi, s, e, validate=False)` → no validation call; same collection as before. `cover_types` checks (pure Python) still run with `validate=False`.
- Default `validate=True` keeps today's behaviour for DW, and for embedding everything except the latest-year false rejection.
- A mid-year embedding window inside a valid year (e.g. `[2024-06-01, 2024-09-01)`) now passes validation and returns an empty collection (images are stamped Jan 1). The docstring already says to use whole-year windows.

## Acceptance criteria
- [ ] DW `validate=False` never calls the validator; default calls it once → mocked test in `tests/test_dynamicworld.py`
- [ ] Embedding `validate=False` never calls the validator; default calls it once → mocked test in `tests/test_satellite_embedding.py`
- [ ] Embedding validator passes years `(Y, Y)` to `validate_collection_year_range` for `[Y-01-01, Y+1-01-01)`, and `(Y1, Y2)` for a multi-year window → mocked test
- [ ] `uv run pytest -q -m "not ee"` passes; `factory-check` PASS
- [ ] CI green on the PR

## Decisions from the interview
- DW latest-year rejection → not changed (real record overrun); `validate=False` covers tgbs_rs.
- Embedding validator → keep public name/signature, switch implementation to year-based (fixes direct callers too).
- Parameter name → `validate`, keyword with default `True` (backward compatible).
- Release → CHANGELOG `[Unreleased]` only; no version bump or tag in this PR.
- Testing → offline mocks only; no live EE.
