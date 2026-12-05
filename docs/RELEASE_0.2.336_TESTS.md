# v0.2.336 — Phase 0M endurance and resource checks

Baseline v0.2.335. Fourth of four planned performance batches; no runtime behavior, schema, API, dependency or security-policy changes. All runtime changes since 0M began remain intact. The original expansion roadmap and Android archive are preserved. See [methodology](PHASE_0M_PERFORMANCE.md).

## Changes

- `tools/benchmark_openrf.py`: opt-in bounded endurance cycles with synthetic commits, readback, concurrent HTTP reads, count/order/provenance checks, drain, idle CPU, RSS, thread/FD sampling, database integrity checks and persisted count after shutdown. Report schema 1 retains its original fields and only adds endurance data when enabled. Original timings are collected before endurance. No user database path, no native launch or hardware action.
- `tests/test_benchmark_openrf_v333.py`: three additional tests for signed resource deltas, rejected budgets, and isolated subprocess workload/persistence contracts.
- `.github/workflows/openrf-linux.yml`: extend the existing benchmark smoke to three cycles per profile on the Python 3.11 leg. No CI wall-time, memory or resource-count floor; correctness failures remain failures. Existing quality, coverage and browser gates unchanged.

## Repeat measurements

Three fresh runs per profile, 10,000 synthetic observations, 20 samples, one-second idle interval; command `python tools/benchmark_openrf.py --rows 10000 --samples 20 --idle-seconds 1 --repeats 3`. Same reported Python 3.13.5, SQLite 3.46.1, x86-64 Linux and five available logical CPUs as the earlier matched v0.2.333/v0.2.334 reports. Different run times and host load; not a controlled simultaneous comparison. The original five-second baseline is retained separately. See [v0.2.333 matched baseline](PERFORMANCE_COMPARISON_0.2.334_BEFORE.json), [v0.2.334](PERFORMANCE_COMPARISON_0.2.334_AFTER.json), [v0.2.336](PERFORMANCE_FINAL_0.2.336.json).

| Default-service metric (median of three runs) | v0.2.333 | v0.2.334 | v0.2.336 |
|---|---:|---:|---:|
| DB list (ms) | 46.18 | 30.32 | 31.12 |
| HTTP list (ms) | 77.46 | 60.95 | 62.70 |
| Insert/readback (ms) | 2.16 | 1.61 | 2.12 |
| Backend readiness (ms) | 224.45 | 240.79 | 343.05 |
| Initial RSS (MiB) | 109.33 | 109.19 | 109.50 |
| Peak workload RSS (MiB) | 139.09 | 139.66 | 139.44 |

The earlier large-read gains persist in this repeat; no new runtime speed gain is claimed. Startup was slower than the earlier matched run; short idle and write measurements are variable. The response contract and full observation payload remain unchanged. No speed target is set from these measurements.

## Endurance measurements

One independent run per profile, 15 cycles each, with 2 seconds idle per cycle; see [raw report](PERFORMANCE_ENDURANCE_0.2.336.json). Each profile starts with 10,000 synthetic observations and 20 initial benchmark writes. Each cycle adds one committed synthetic observation and performs three concurrent GETs; 45 endurance GETs per profile, 90 total. The final persisted count is 10,035 per profile. All count, ordering, readback, request drain, provenance, listener closure and SQLite integrity checks passed.

| Metric | Default | Reduced |
|---|---:|---:|
| Active + idle cycle duration (seconds) | 31.66 | 31.66 |
| Weighted idle CPU (% of one logical core) | 0.385 | 0.205 |
| RSS before endurance (MiB) | 118.91 | 118.06 |
| RSS after endurance (MiB) | 118.17 | 118.75 |
| RSS change (MiB) | -0.74 | +0.69 |
| Threads (before and all 15 checkpoints) | 13 | 11 |
| FD count (before and all 15 checkpoints) | 6 | 6 |
| Net threads/FDs after shutdown vs pre-server | 0 / 0 | 0 / 0 |

RSS remained within a small range during this bounded run; after shutdown it was still 11.61/12.25 MiB above the post-import/pre-server reference, respectively. No leak-free claim: allocator retention, other workloads, longer test durations and physical integrations require further investigation. Idle CPU excludes active cycle work but includes the benchmark process; no battery or hardware inference. Descriptor counts include the transient enumeration FD. No timing or resource thresholds are imposed in CI.

## Validation and outstanding gates

- Nine benchmark contract tests passed (three new); 63 additional targeted release, storage, HTTP drain, optional feature, local authentication and vector-map tests passed. Both small CI-style profile runs passed. Six repeat timing runs and two endurance runs completed.
- 384 Python source compilation/grammar checks, generated HTML, synchronized version markers, API route inventory, all 231 JavaScript regression suites, shell and JavaScript syntax checks, and HTTP-only security/map-asset preflight passed.
- Complete cumulative archive verification and deterministic rebuild, managed file preservation and original expansion roadmap/legacy Android preservation checked. Existing documentation and benchmark history retained.
- Full Python suite, coverage, rendered Chromium, pinned Ruff/mypy not repeated in this development-tooling-only patch; fresh CI required. Previously tracked SQLite connection warnings and native/blocked shutdown validation remain under 0H. Native Kiwix isolation remains under 0G. External installer, license clearance, ARM64, real nationwide data, multi-hour workloads and Raspberry Pi power/thermal/physical validation remain outstanding. No installation or GitHub push performed here.
- Four planned 0M implementation batches delivered, not all performance exit gates validated. Revisit the deferred security/stability software issues before starting 0N; three planned 0N releases remain, excluding corrective and deferred releases.
