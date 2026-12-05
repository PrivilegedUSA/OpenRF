# v0.2.333 — Phase 0M measurement foundation

Baseline v0.2.332; no runtime behavior, dependency or schema changes beyond synchronized release identifiers. Added `tools/benchmark_openrf.py`, six deterministic benchmark contract tests, one small Python 3.11 CI smoke step (no speed gate), [methodology](PHASE_0M_PERFORMANCE.md), raw [baseline report](PERFORMANCE_BASELINE_0.2.333.json), and roadmap/navigation updates. Original expansion roadmap and legacy Android code remain untouched. Prior 0L fresh CI has not been independently confirmed.

## Measured reference

`python tools/benchmark_openrf.py` on the development Linux x86_64 container, Python 3.13.5, SQLite 3.46.1, five available logical CPUs; temporary filesystem; no physical Pi, native Kiwix, hardware, Electron, browser or real user data. Three runs per profile, 10,000 explicitly synthetic observations, 20 samples per operation, five seconds idle per run. Values are medians of the three per-run medians (startup sums the four measured stages per run); memory is median of the initial or after-workload process readings. Nearest-rank p95 is summarized across runs, not pooled. See raw report for individual runs and exact units.

| Measurement | Default services | Reduced services |
|---|---:|---:|
| Backend initialization + first requests | 350.81 ms | 308.85 ms |
| Server construction only | 76.06 ms | 22.12 ms |
| Initial RSS | 109.37 MiB | 107.98 MiB |
| Peak RSS after workload (getrusage) | 139.79 MiB | 138.45 MiB |
| Initial threads | 13 | 11 |
| Idle process CPU (% of one core) | 0.318% | 0.253% |
| Repository stats | 1.61 ms | 1.66 ms |
| Repository list (10,000) | 48.49 ms | 49.71 ms |
| Repository single lookup | 0.47 ms | 0.42 ms |
| Repository validated insert/readback | 2.17 ms | 2.14 ms |
| HTTP health | 0.55 ms | 0.49 ms |
| HTTP stats | 2.60 ms | 2.41 ms |
| HTTP observations | 84.86 ms | 80.47 ms |
| HTTP observations p95 | 105.10 ms | 99.68 ms |
| HTTP feature status | 0.75 ms | 0.79 ms |
| HTTP HTML shell | 0.69 ms | 0.78 ms |
| Server shutdown | 204.53 ms | 196.99 ms |

Both profiles return 5,046,692 bytes of observations at this fixture size. Full profile initialized 34 registered services; reduced profile initialized one, disabled 27 and had six dependency-unavailable services in each run. Initialization is not proof of hardware capability. The results suggest investigation of import overhead and large observation serialization/listing; no speed improvement is claimed and no thresholds are set. Short idle sampling is not a long-running leak or power test. Filesystem, system load, optional libraries and actual regional/cellular datasets can materially change results.

## Validation

- 383 Python source compilation/minimum grammar checks; generated HTML, release identifiers and generated API inventory checks passed.
- Six benchmark contract and 12 release regression tests passed; JavaScript canonical release identifier test passed. Both-profile quick smoke and additional 12,000-row full-profile smoke passed (existing 10,000-response cap retained). Workflow YAML parsed successfully; existing job gates retained.
- HTTP-only browser preflight passed, including offline tile/glyph contracts. No rendered browser validation in this patch; full Python/JavaScript regression, coverage and Ruff/mypy were not repeated locally. CI confirmation pending. Deferred 0G/0H, target-platform, native installer and redistribution validation remain outstanding.
- Complete cumulative release staging and ZIP integrity checks passed; original expansion roadmap, archived Android source and all previous managed paths retained. No actual updater installation or push performed here.
