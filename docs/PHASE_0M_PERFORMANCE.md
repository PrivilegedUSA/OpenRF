# Phase 0M — performance and resource baseline

## Planned batches

1. v0.2.333: measurement foundation (delivered).
2. v0.2.334: Backend: profile expensive repository queries, large map/coverage datasets, caching and worker overhead. Preserve response contracts, freshness and privacy; demonstrate before/after evidence.
3. v0.2.335 (delivered). Frontend: measure and reduce redundant loading, polling and map rendering; preserve interaction, offline behavior and security. Use rendered browser measurements, not server timing as a substitute.
4. v0.2.336 (planned implementation delivered). Extended reliability: long-running workloads, idle/background activity, optional modules and memory growth. Establish evidence-based regression checks; physical power, thermal and hardware validation are separate.

## Run on Linux, WSL or Raspberry Pi OS

From the source root, with no external dependencies beyond Python 3.11+:

```bash
python3 tools/benchmark_openrf.py > /tmp/openrf-performance.json
```

Default: three fresh subprocesses per profile (alternating full and minimal), 10,000 synthetic observations per process, 20 samples per operation, five seconds of idle observation. Quick correctness smoke:

```bash
python3 tools/benchmark_openrf.py --rows 100 --samples 2 --idle-seconds 0.1 --repeats 1
```

Try `--rows 1000`, `--rows 12000` (tests the existing 10,000-row response cap), or `--rows 100000` (bounded maximum). Adjust `--samples`, `--idle-seconds`, `--repeats` and `--profile full|minimal|both`. Redirect stdout to a new report outside the repository; no report is sent externally. The tool does not take a database path or touch the installed application database. The parent creates and deletes a fresh temporary home for every subprocess, clears OpenRF/Kolibri/FCC and Python environment overrides, and uses an ephemeral authenticated IPv4 loopback listener. Native Kiwix is explicitly disabled in both profiles. The audit guard restricts Python socket binds/connections to the fixture listener and blocks native command launches; it is not an OS sandbox. Do not use it with untrusted code. No RF receiver or native daemon operation is requested. The synthetic observations have no GPS, frequency or RSSI and are marked DEMO.

## Report contract (schema version 1)

- Environment: Python, SQLite, OS, architecture, logical/available CPU count. Preserve environment and exact workload when comparing releases.
- Startup: imports, fresh repository initialization, server construction, then first health and authenticated feature-status request, separately measured. This is backend in-process readiness, not cold boot or Electron/CLI launcher startup; it excludes interpreter launch and Valhalla orchestration.
- Idle: actual wall duration, process CPU seconds and percent of one logical core, plus current RSS (Linux `/proc/self/status`, KiB), peak RSS (Linux `getrusage`, KiB), and thread count before/after. Includes application and benchmark client process, not system-wide or child-process resources. Peak and current RSS use different kernel accounting. No conversion to watts or battery life.
- Database: bulk seeding is separately timed and is fixture preparation, not public ingestion throughput. Measure actual repository stats, list, single read and validated insert/readback. Reads run before writes. List caps at 10,000 records by existing contract; stats reflect all rows. A write grows the fixture by one per sample.
- HTTP: authenticated GETs for health, stats, observations, feature status and HTML shell. Each sample opens a fresh loopback connection and reads all bytes. One untimed warm-up per endpoint; check status/body each time and record response byte length. Includes HTTP client overhead, response serialization and transport; not browser render time. DB list/stat measurements check fixture correctness before timing.
- Timing summaries: sample count, minimum, median, nearest-rank p95 and maximum in milliseconds; no pooling across different profiles or hosts. Small sample p95 is noisy. Startup/shutdown are single observations per process; compare medians across repeats, not a single outlier. JSON preserves unrounded samples' summaries; published tables round for readability.
- Profiles: `full` means default optional-service configuration (not all hardware installed), `minimal` disables all explicitly disableable startup service IDs. Report real initialized/disabled/dependency-unavailable/unavailable states, not hardware connectivity. Both use fresh data, and initialization can depend on installed optional libraries.

CI runs a small correctness smoke on Python 3.11. No latency/RSS floor is enforced on shared runners; existing coverage, lint, browser, and release gates remain. The initial v0.2.333 benchmark patch did not optimize runtime code. Baselines are environment-specific and should be repeated on the intended Pi, WSL storage and representative large datasets before setting performance targets.

## Initial measurements

See the [v0.2.333 validation record](RELEASE_0.2.333_TESTS.md) and [raw schema-1 report](PERFORMANCE_BASELINE_0.2.333.json) for the actual measurements and constraints. Future patches should compare using the same commands and configuration, preserve old records, and distinguish meaningful improvements from noise.

## Backend optimization comparison (v0.2.334)

See [validation](RELEASE_0.2.334_TESTS.md), [matched v0.2.333 rerun](PERFORMANCE_COMPARISON_0.2.334_BEFORE.json) and [v0.2.334 results](PERFORMANCE_COMPARISON_0.2.334_AFTER.json). Both reports used identical `--rows 10000 --samples 20 --idle-seconds 1 --repeats 3` parameters. Keep the original five-second baseline separate. No speed assertion is added to CI. The observation API still returns up to 10,000 full records; pagination/response pruning would require a separate frontend/API compatibility review. Existing coverage metadata and spatial caches are retained; real nationwide data, broad optional import changes, worker scheduling and physical power/thermal measurements are not validated by this synthetic workload.

## Frontend efficiency (v0.2.335)

See [validation and reproducible operation counts](RELEASE_0.2.335_TESTS.md). The Node regression fixture measures specific eliminated operations, not Chromium layout time or process utilization. Existing browser CI gates remain mandatory. No live map, real transfer or hardware speed claims.

## Bounded endurance and resource monitoring (v0.2.336)

```bash
python3 tools/benchmark_openrf.py --rows 10000 --samples 20 --idle-seconds 1 --repeats 1 --endurance-cycles 15 --cycle-idle-seconds 2 > /tmp/openrf-endurance.json
```

The optional endurance stage follows the existing timing suite so its extra work does not change the original measurements. Each cycle commits one synthetic observation, verifies its readback, performs three concurrent authenticated loopback GETs (health, stats, observations), verifies count/order/DEMO provenance, waits for admitted HTTP requests to drain, then samples idle CPU and process resources. The report includes current RSS, peak RSS, thread count and descriptor count before/after the cycles and after server shutdown; the pre-server reference is taken after imports. Linux `/proc/self/fd` enumeration includes its transient descriptor, consistently counted. HTTP request completion can precede actual thread exit; snapshots are diagnostic, not hard resource ceilings. SQLite integrity and persisted row count are verified after shutdown as well as integrity before shutdown. This is not an abrupt-power-loss test.

The stage is disabled by default; schema-1 reports without it keep the original shape. With it enabled the optional `endurance` object and parameters are added. Limits: 0–120 cycles, 0.1–10 seconds idle per cycle, at most 180 seconds cumulative cycle idle per worker; the existing subprocess timeout still applies. Each profile uses independent disposable data. Native processes, RF actions, external network and personal data are excluded as before. CI exercises three cycles in each profile, enforcing correctness/integrity, not noisy timing or RSS limits. Allocator retention can increase RSS without a leak; stable counts during a bounded run do not prove leak freedom.

See the [v0.2.336 validation record](RELEASE_0.2.336_TESTS.md), [repeat timing report](PERFORMANCE_FINAL_0.2.336.json) and [endurance report](PERFORMANCE_ENDURANCE_0.2.336.json). The original baseline and prior comparison remain intact. No new runtime optimization is introduced in this batch. Physical power, thermal, native readers, target-device and representative large geographic data workloads remain open. Revisit deferred 0G and 0H before 0N.
