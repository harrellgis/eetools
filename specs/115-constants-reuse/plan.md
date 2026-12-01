# Plan: use constants.py values where they are typed again (#115)

Small path (chore). Budget: ~15 lines added, ~25 removed. No tests added: pure refactor, no value or signature changes; existing `-m "not ee"` suite must stay green.

**Goal:** literals that duplicate a `constants.py` value reference the constant instead, so a change in one place follows everywhere.
**Acceptance:**
- Each literal below is replaced by its constant; resolved values are identical.
- No public name or default value changes (defaults resolve to the same number).
- `factory-check` PASS.

## Re-verified against v0.18.0 (audit was v0.11.0)
| Item | Current state | Action |
|---|---|---|
| HLS source band lists | `sensors/hls/preprocessing.py:92,111` (also output list `:93,112`) | → `HLS_L30_SOURCE_BANDS`, `HLS_S30_SOURCE_BANDS`, `HLS_COMMON_BANDS` |
| S2 band list | `sensors/sentinel/preprocessing.py:66-79` | → `[*S2_BANDS, "SCL"]` |
| S2 `0.0001` | `sensors/sentinel/masking.py:232` | → `S2_SCALE_FACTOR` |
| S2 SCL class `6` | `sensors/sentinel/masking.py:231`; no constant exists | add `S2_SCL_WATER_CLASS = 6` to `constants.py` |
| ESA `50`, `80` | `sensors/esa/preprocessing.py:43` | → `ESA_CLASS_MAP["built_up"]`, `ESA_WC_WATER_CLASS` |
| ESA water dup | `constants.py:525` `ESA_WC_WATER_CLASS = 80` repeats `ESA_CLASS_MAP` | → `= ESA_CLASS_MAP["permanent_water_bodies"]` |
| CHIRPS `5566` | `sensors/chirps/preprocessing.py:254` (`export_total_rainfall_table`; `:368` already fixed) | → `CHIRPS_NATIVE_SCALE_M` |
| io `-9999` | `io.py:81` (Drive export) | → `GCS_EXPORT_NODATA["float32"]` |
| `int(1e10)` cap | **Dropped:** already named `GCS_EXPORT_MAX_PIXELS` | none |
| `1e13` (same class, found on re-check) | `io.py:92,314`, `zonal.py:431`, `utils.py:281,321` | → `DEFAULT_MAX_PIXELS` (same value) |

Left alone: `zonal.py:375` `unmask_value=-9999` (a class-code sentinel, not export nodata); docstring prose mentioning the numbers.

## Tasks
### 1. Replace the literals
- Files: `constants.py`, `io.py`, `zonal.py`, `utils.py`, `sensors/{hls,sentinel,esa,chirps}/*.py`
- Reuse: the constants in the table.
- Verify: `factory-check --quick`; `uv run pytest -q -m "not ee"`; `rg` shows no remaining copies of the replaced literals.
- Est: ~15 added / ~25 removed

## Risks / open points
- None needing a decision. Synthetic `ee` tests not run (would spend EECU); the change is value-identical.
