# v0.2.334 — Phase 0M backend optimization

Baseline v0.2.333; second of four planned performance batches. No endpoint, JSON response schema, observation cap, security-policy or runtime dependency changes. Original roadmap and legacy Android sources remain intact.

## Runtime changes

- `openrf/storage.py`: use a tuple cursor with column names captured once for the observation list; retain all fields, ordering and the existing 10,000-row cap. Compute statistics in one SQL read snapshot; do not cache private data. Read back new observation and capture rows by ID inside their original transaction rather than reconnecting or retrieving the capture history. The context manager commits before the result is returned. Add two idempotent session lookup indexes for observations and captures. Index creation on existing databases costs time and disk space, and subsequent writes maintain the indexes; back up before updating large databases. No row rewriting or destructive migration.
- `openrf/survival_qr.py`: defer bundled QR table loading until an explicitly requested valid guest address. Guest URL checks and PNG contents unchanged. No broad optional-service startup or worker scheduling changes.
- `tests/test_storage_performance_v334.py`: six deterministic contract tests. Existing API, capture, report, migration, security and browser checks remain unchanged.

## Matched measurements

Both revisions run the existing benchmark on the same development x86-64 Linux container (Python 3.13.5, SQLite 3.46.1, five available logical CPUs), with `python tools/benchmark_openrf.py --rows 10000 --samples 20 --idle-seconds 1 --repeats 3`. Fresh synthetic fixtures per run, no real RF or user data. Values are medians across three runs per profile (of per-run medians for repeated operations). See [before](PERFORMANCE_COMPARISON_0.2.334_BEFORE.json) and [after](PERFORMANCE_COMPARISON_0.2.334_AFTER.json) for raw reports; the original v0.2.333 five-second baseline is preserved separately.

| Metric | Default before | Default after | Reduced before | Reduced after |
|---|---:|---:|---:|---:|
| DB observation list (ms) | 46.18 | 30.32 | 47.70 | 30.46 |
| HTTP observation list (ms) | 77.46 | 60.95 | 81.36 | 63.64 |
| DB validated insertion/readback (ms) | 2.16 | 1.61 | 2.03 | 1.77 |
| DB stats (ms) | 1.67 | 1.59 | 1.59 | 1.52 |
| Backend initialization and first requests (ms) | 224.45 | 240.79 | 158.11 | 167.54 |
| Initial RSS (MiB) | 109.33 | 109.19 | 106.91 | 106.76 |
| Peak RSS (MiB) | 139.09 | 139.66 | 137.38 | 137.42 |

Observation HTTP payload remains exactly 5,046,692 bytes in all runs. Observed startup times increased; no startup, idle CPU, overall memory or battery improvement is claimed. Short repeated measurements can vary with system load; do not infer causality from small differences. QR lazy loading is a verified import boundary, not proof of faster startup. No CI timing gates.

A separate SQLite microbenchmark used 100,000 synthetic DEMO observations, 100 of which belonged to one investigation (every 1,000th row), no captures, and `session_report_snapshot(session_id, include_demo=True)`. Alternated the two new indexes absent/present twice, with one untimed read and 20 timed reads per state per pass (40 samples per state). Complete result equality was checked. Median 25.82 ms without indexes, 1.14 ms with indexes. Sparse synthetic query, not a general session-report speed promise; benchmark overlapped the full regression run. All original indexes remained. Real nationwide map/coverage packs and WSL/Pi storage were not benchmarked; existing coverage caching was retained. No response pruning or unsafe caching.

## Validation

- Six new regression tests passed, including field/ordering/cap equivalence, fresh statistics after an independent commit, one-connection readbacks, migration/index plan and integrity, and lazy QR loading. Twelve release tests passed separately.
- 384 Python source checks, generated HTML, release identifier and API inventory checks passed. All 230 JavaScript suites and shell/JS syntax checks passed. HTTP-only browser security and map asset preflight passed (rendered browser not run).
- Full Python regression run: 1,171 tests passed (185.271 s, Python 3.13.5). Two previously tracked unclosed SQLite connection ResourceWarnings were observed; not suppressed or marked resolved (0H follow-up). Independent storage/capture/report/serial/QR targeted runs also passed.
- Local Ruff/mypy unavailable (pinned Ruff not installed); coverage-instrumented run not repeated. Actual Chromium, Python 3.11/3.14 CI, native installer, Pi, Kiwix and physical hardware validation remain outstanding. No GitHub push or updater installation performed here.
- Deterministic archive staging, complete ZIP verification, managed path preservation, and byte-for-byte original expansion roadmap/legacy preservation checked.
