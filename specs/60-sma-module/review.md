# Review: spectral mixture analysis module, ported from tgbs_rs (#60)

Sources: codex review · simplifier (stopped before it reported; Claude ran the spec and bloat check against `spec.md`/`plan.md` itself) · factory-check bloat

| # | source | file:line | finding | confidence | decision | reason / commit |
|---|--------|-----------|---------|------------|----------|-----------------|
| 1 | codex review | `specs/60-sma-module/plan.md:34` | Tests use tolerances; bit-identity with tgbs_rs `3154bec` not demonstrated or recorded | medium | act | Recorded below: exact cross-run, every output identical |
| 2 | factory-check | `src/eetools/sma.py:106` | PLR0913 `qa_row` has 6 args | high | skip | Spec-approved signature: QA thresholds as keyword-only plain params in place of tgbs_rs `EndmemberQA`; bundling them in a config type is what the spec rules out |
| 3 | factory-check | `src/eetools/sma.py:162` | PLR0913 `candidates` has 14 args | high | skip | Same reason: 8 keyword-only thresholds mirror tgbs_rs `EndmemberRules` fields so tgbs_rs passes `**rules.model_dump(include=...)`; plus `band_map` |
| 4 | Claude (spec check) | `src/eetools/sma.py` | Section banners | low | skip-silent | Repo style (`zonal.py`, `utils.py`, `thresholding.py` use the same banners) |

Spec check (Claude): every acceptance criterion has a test or record; nothing outside the spec's In list; no tgbs_rs config types or file I/O; one tgbs_rs term (`gv_height_m`) reworded in the `candidates` docstring (`f185363`).

## Bit-identity cross-run (acceptance criterion)
`/var/folders/lq/7zmylls52_x6kpcbwqd90t0h0000gn/T/identity-60.py`, run with tgbs_rs's venv (tgbs_rs `3154bec`, scipy 1.17.1) and this branch's `src/` first on `PYTHONPATH`. Seeded inputs: 3000 noisy Dirichlet mixes plus a too-bright and an all-shade pixel; random woody/CHM layers.
Exact equality (`np.array_equal`, `==`) for: `fcls` (fractions, RMS), `sto_fractions`, `unmix_pixels` (all 7 metrics, NaN-equal), `qa_row` (default, custom thresholds with `p95`, empty input), `candidates` (default rules and changed rules), `vertex_spectra` (`top=0.01`, `top=1.0`, a fixed Soil class). Result: `ALL IDENTICAL`.

## Test sensitivity
`sensitivity.py --base main -- uv run pytest -q tests/test_sma.py` → SENSITIVE (14 tests fail without the branch's `src/`, pass with it).

## Real-data check
None: no `## Real data` in `AGENTS.md`, and the port is new on this branch (no `main` baseline). Identity with tgbs_rs is covered by the cross-run.

Rounds: 1/2 · Final factory-check: `RESULT: PASS with warnings (fix each, or justify it in review.md)` (the two PLR0913 rows above; snapshots PASS, none changed)
Unresolved: none
