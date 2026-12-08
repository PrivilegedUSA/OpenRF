# OpenRF changelog

Recent releases (v0.2.320 onward). Earlier entries are archived in original order; overlapping version ranges reflect the original branch history, not duplicate releases. See the [release validation index](docs/releases/README.md).

## Historical changelog index

- [Part 01 — v0.2.269–v0.2.319](docs/changelog/PART_01.md) (60 entries)
- [Part 02 — v0.2.195–v0.2.271](docs/changelog/PART_02.md) (60 entries)
- [Part 03 — v0.2.125–v0.2.194](docs/changelog/PART_03.md) (60 entries)
- [Part 04 — v0.2.19–v0.2.101](docs/changelog/PART_04.md) (60 entries)
- [Part 05 — v0.2.0–v0.2.173](docs/changelog/PART_05.md) (60 entries)
- [Part 06 — v0.2.174–v0.2.177](docs/changelog/PART_06.md) (4 entries)

## OpenRF v0.3.9 — Authenticated browser smoke correction

- Replace CSP-sensitive in-page polling with bounded runner-side evaluation and a locator property assertion for decoded journal media. Keep runtime CSP and all smoke requirements unchanged. Phase 3 remains next. See [validation](docs/RELEASE_0.3.9_TESTS.md).

## OpenRF v0.3.8 — Phase 2E Journal map integration and export

- Add opt-in historical journal markers for vector and raster maps, direct saved entry opening, presence filters and a bounded read-only ZIP export with explicit location/media/link disclosure choices. No new schema or dependency. Unencrypted export may contain sensitive text or media metadata; large selections require narrower filters. See [journal guide](docs/FIELD_JOURNAL.md) and [validation](docs/RELEASE_0.3.8_TESTS.md).

## OpenRF v0.3.7 — Phase 2D Journal application integration

- Add explicit historical snapshots of saved weather readings, RF observations, investigations, survey captures and recorded breadcrumb trips. Browse bounded pages, retain source provenance and units, reject changed selection and stale entry revisions, retain a snapshot if its source is changed/deleted, and open relevant source workspaces without starting live collection. Private additive SQLite table, cascade deletion, bounded snapshot count and four authenticated endpoints. See [journal guide](docs/FIELD_JOURNAL.md) and [validation](docs/RELEASE_0.3.7_TESTS.md).

## OpenRF v0.3.6 — Phase 2C Journal media attachments

- Add explicit local photo and audio attachments for saved journal entries, bounded SQLite BLOB storage, metadata listing, authenticated original downloads, safe previews, revision-checked add/remove and cascade deletion. Browser camera and microphone capture are opt-in and staged until explicit attachment; physical-device testing pending. Existing database backup limit remains 16 MiB; large media collections can exceed it. See [journal guide](docs/FIELD_JOURNAL.md) and [validation](docs/RELEASE_0.3.6_TESTS.md).

## OpenRF v0.3.5 — Phase 2B Journal location integration

- Add optional manual coordinates and explicit local gpsd snapshots, capture-time freshness and accuracy guards, server-authenticated unsaved snapshot tokens, additive nullable location storage, and saved-location map centering. Preserve stacked layout, newest-first sorting, revision protection and legacy text-only edits. No background GPS collection or new routes. See [journal guide](docs/FIELD_JOURNAL.md) and [validation](docs/RELEASE_0.3.5_TESTS.md).

## OpenRF v0.3.4 — Field Journal layout and list controls

- Stack the full-width editor above saved entries at all widths; add whole-journal sort choices, exact tag filtering and clear filters, keeping newest-created first by default. Focus the editor on saved entry selection and hide Delete until a saved entry is selected. No schema or write API changes. Phase 2B remains next. See [validation](docs/RELEASE_0.3.4_TESTS.md).

## OpenRF v0.3.3 — Phase 2A Field Journal foundation

- Add a private local journal workspace with explicit note creation, editing, deletion, categories, tags, literal search and pagination. Add an additive main SQLite table, revision conflict detection, bounded authenticated routes and text-only DOM rendering. GPS, attachments, context references, map layers and export remain future Phase 2 batches. See [journal guide](docs/FIELD_JOURNAL.md) and [validation](docs/RELEASE_0.3.3_TESTS.md).

## OpenRF v0.3.2 — Sidebar startup correction

- Preserve explicit workspace selections during delayed startup, provide visible startup failure reporting and generate a parser-ordered classic runtime from the same modular sources. Correct stale route-count test; no Phase 2 expansion. See [validation](docs/RELEASE_0.3.2_TESTS.md).

## OpenRF v0.3.1 — Phase 1B Field Toolkit integration

- Add an explicit local gpsd snapshot with freshness and accuracy guards, coordinate transfer to calculators, device-local/UTC date controls, and offline HGT point elevation lookup. Distinguish GNSS altitude and course from terrain and compass; calibrated compass unsupported until a compatible driver is implemented and tested. No automatic GPS collection, online terrain fallback, schema changes or new dependencies. See [validation](docs/RELEASE_0.3.1_TESTS.md).

## OpenRF v0.3.0 — Foundation development milestone

- Close planned Phase 0 and Phase 0P development batches following operator-confirmed v0.2.350 installation and CI. Defer further independent review by operator decision; retain residual security, native, hardware and public-release validation requirements. Synchronize all release identifiers, update current roadmap and contributor status, and retain complete history. No new features, schema, API, security-policy or dependency changes. Phase 1B is next. See [validation](docs/RELEASE_0.3.0_TESTS.md) and [acceptance](docs/PHASE_0P_ACCEPTANCE.md).

## OpenRF v0.2.350 — Phase 0P-H repository hygiene and acceptance review

- Organize older release validation records by patch range, preserve the original changelog sequence in six linked archive sections, and verify the generated validation index and local links during preflight. Strengthen generated-file exclusions and archive rejection checks. Record consolidated [milestone acceptance criteria](docs/PHASE_0P_ACCEPTANCE.md) and [validation](docs/RELEASE_0.2.350_TESTS.md). Original expansion roadmap and application behavior retained. Milestone acceptance remains pending.

## OpenRF v0.2.349 — Phase 0P-G expanded development quality checks

- Expand strict mypy and the broader Ruff pass from two to six security-critical modules, sharing one explicit scope. Add targeted Bugbear rules and three measured branch/statement coverage floors without weakening existing checks. Type the local authorization interface, static manifest parser and TLS context factory; preserve transport behavior. Add fail-closed quality-gate regression tests and update developer guidance. Pinned tool execution remains pending in CI. No API, schema or mandatory dependency changes. See [validation](docs/RELEASE_0.2.349_TESTS.md).

## OpenRF v0.2.348 — Phase 0P-F safe rendering and static resources

- Replace the server's static allowlist branches with a validated explicit resource manifest, preserving all 121 registered URLs, shell authentication, MIME/cache controls and approved MapLibre override names. Reject symlinks and special files with descriptor-relative reads. Add escape-by-default text/quoted-attribute templates, migrate selected rows and selector/append sinks to safer rendering, harden raw numeric-field interpolation, inventory remaining markup sinks and add regression tests. Correct stale indirect event dependency coverage. No API or schema changes, new features or mandatory dependencies. See [review and validation](docs/RELEASE_0.2.348_TESTS.md).

## OpenRF v0.2.347 — Phase 0P-E frontend event modularization

- Split the 1,617-line event bindings module into nine feature-specific ES modules and an 11-line explicit re-export facade. Preserve all 67 original function bodies and `app.js` call sites byte-for-byte. Register only the nine new assets in the existing allowlist; synchronize and validate their release-version imports. Adapt existing tests to the real module graph and retain historical source/registration checks. No API, schema, feature, runtime dependency or security-policy change. See [validation](docs/RELEASE_0.2.347_TESTS.md).

## OpenRF v0.2.346 — Phase 0P-D validation follow-up

- Migrate authored validation failures through Survival Library, weather, trail, surveillance, cellular, camera, emergency, mesh, map and report handlers. Keep conversion/parsing rejections close to input parsing and propagate unexpected service faults to the shared HTTP boundary. Preserve completed AI answers when optional autosave fails, with privacy-safe diagnostics. Redact native reader failure status and stop reader on unexpected verification faults. Add real-HTTP fault injection and malformed input regressions; no endpoint paths, schemas or mandatory dependencies changed. Record residual domain diagnostic concerns and shift the remaining 0P-E–H targets by one version. See [validation](docs/RELEASE_0.2.346_TESTS.md).

## OpenRF v0.2.345 — Phase 0P-D HTTP exception boundary

- Introduce an explicit `RequestValidationError` compatible with existing Python validation callers, migrate authored request guards, and unify GET, DELETE, normal POST and early POST exception translation. Unexpected unhandled faults return a generic 500 and type-only warning; disconnects or faults after a response starts close the transport rather than writing a second status. Split sharing start/stop and portable export/restore into four independently registered handlers. Separate raw storage errors from validation for selected binary upload routes; preserve useful validation messages including CHIRP parser guards. Audit broad HTTP catches and inventory residual domain and legacy local catches. No endpoint paths, schemas or mandatory runtime dependencies changed. Some legacy 4xx catches remain; final full-suite and CI confirmation required. See [validation and residual audit](docs/RELEASE_0.2.345_TESTS.md).

## OpenRF v0.2.344 — Phase 0P-C native reader isolation

- Add a capability-gated Landlock ABI 4+ filesystem/TCP defense layer, supervised native reader lifetime, private HOME, descriptor-pinned archive alias, ctime-sensitive identity, conservative missing-IPv6-procfs handling and a script/form-disabled native frame. Guest native browsing defaults off; explicit trusted-local compatibility mode cannot enable guest rendering. Original downloads and non-ZIM operations remain available. Native Kiwix and actual kernel enforcement still require validation. Legacy saved-location fingerprints require reopening and resaving. No mandatory runtime dependencies or schema changes. See [validation](docs/RELEASE_0.2.344_TESTS.md).

## OpenRF v0.2.343 — Phase 0P-B TLS and transport security

- Default guest sharing to HTTPS at the UI, API and service boundaries. Require an explicit `confirm_cleartext: true` boolean for HTTP; never fall back when TLS setup fails. Generate a temporary self-signed certificate with 24-hour backdating and 48-hour future validity, modern ECDHE/AEAD TLS 1.2 suites, and unchanged two-hour maximum session duration. Use Linux suspend-aware BOOTTIME with a conservative nondecreasing portable fallback. Add transport-policy, handshake, certificate-date and expiration regression checks; clarify fingerprint verification and update the remediation roadmap. No schema, route or mandatory dependency changes; HTTP API clients must opt in explicitly. See [validation](docs/RELEASE_0.2.343_TESTS.md).

## OpenRF v0.2.342 — Phase 0P-A guest sharing availability

- Bound guest request-header time and bytes, enforce per-client and global connection limits, authenticate before storage checks, pause and recover from transient storage failures, revoke definite identity changes, reject inventory contention without queuing, limit guest previews, retry incomplete cleanup, and redact unexpected guest worker logs. Preserve selected-file descriptor/revision validation, transport policy and existing routes. Add twelve local-socket and lifecycle regressions, update paused-state UI and document the eight-batch external review extension. No schema or dependency change; see [validation](docs/RELEASE_0.2.342_TESTS.md) and [roadmap](docs/PHASE_0P_EXTERNAL_REVIEW.md).

## OpenRF v0.2.341 — Phase 0N final validation and acceptance review

- Extend private HTTP boundary regression tests to every registered exact route (except public health) and one resolving path for every parameterized route, including early POST handlers; test static alias denial and redact unrecognized paths/methods and malformed HTTP parser diagnostics. Add the Phase 0 completion assessment, residual validation register and explicit milestone acceptance criteria. No feature, route, schema, dependency or access-policy changes. Phase 0 planned implementation delivered, fresh CI and scoped operator acceptance pending; native Kiwix isolation and native/target validation remain open. See [validation](docs/RELEASE_0.2.341_TESTS.md).

## OpenRF v0.2.340 — Phase 0N installation and recovery validation

- Extend the installed-wheel verification with real CLI startup in isolated homes with site-packages disabled, default/reduced service profiles, offline assets, private credential lifecycle, startup collision and permission failure/retry checks, signal shutdown and SQLite integrity. Add three backup/recovery tests for journal sidecars, failed atomic replacement and real optional encrypted WAL snapshots. No application behavior, schema, runtime dependency or security policy changes. Native installers, actual Windows updater/rollback, full optional integration combinations and physical hardware remain unverified. See [validation](docs/RELEASE_0.2.340_TESTS.md).

## OpenRF v0.2.339 — Phase 0N populated-data regression validation

- Add an isolated populated-data compatibility harness that runs trusted prior/current source in separate processes with the same disposable data; compare authenticated API responses, saved settings, records, library metadata, file hashes and SQLite integrity after two restarts. Add two historical-schema/snapshot regressions and a current-source CI restart check. Locally test v0.2.320 and v0.2.338 source upgrades. No runtime behavior, schema, dependency or security-policy changes; actual Windows updater and installed/browser upgrade remain untested. See [validation](docs/RELEASE_0.2.339_TESTS.md).

## OpenRF v0.2.338 — Phase 0H resource ownership follow-up

- Trace and fix both recurring SQLite ResourceWarnings in vector-map test fixtures; assert explicit closure. Protect six database connection setup paths. Track cellular tower and Survival Library catalog workers through shutdown, reject new work after close, recover from thread-launch failures, and roll back cancelled snapshot replacements when cancellation is observed before commit. Preserve recovery-lock ownership on incomplete cleanup. Add six fault-injection regression tests. No schema or dependency change; see [validation](docs/RELEASE_0.2.338_TESTS.md).

## OpenRF v0.2.337 — Phase 0G native reader process hardening

- Restrict the managed Kiwix subprocess environment to basic execution and locale settings, require Linux no-new-privileges through an exec-in-place launcher, close extra descriptors, use a restrictive umask and neutral working directory. Preserve loopback ownership checks and disable policy across admin, guest and AI use. Warn in the native reader UI that the listener is not password-protected. Add three Python security regressions and one frontend assertion. No native HTTP authentication or filesystem/network isolation is claimed; actual Kiwix compatibility remains unverified. See [validation](docs/RELEASE_0.2.337_TESTS.md).

## OpenRF v0.2.336 — Phase 0M endurance and resource checks

- Extend the isolated backend benchmark with bounded mixed read/write/idle cycles, concurrent authenticated GETs, process RSS/thread/descriptor observations, verified request drain, listener closure and SQLite integrity/persisted-count checks. Add three deterministic benchmark contract tests and a short CI endurance smoke without timing or resource floors. Preserve previous performance reports and record final repeat and endurance measurements. No runtime, schema, dependency or security changes. Planned 0M implementation delivered; fresh CI and physical/longer-duration validation remain outstanding. See [validation](docs/RELEASE_0.2.336_TESTS.md).

## OpenRF v0.2.335 — Phase 0M frontend efficiency

- Suspend idle coverage status requests while its panel is not rendered or the browser document is hidden; keep active-transfer polling and explicit refreshes. Replace periodic trail/breadcrumb map attachment checks with renderer lifecycle notifications, including style restoration and listener cleanup. Sort MeshCore contacts using a single pass over message history, preserving the previous ordering. Add deterministic operation-count and lifecycle regression coverage. No API, schema, dependency or security changes. See [validation](docs/RELEASE_0.2.335_TESTS.md).

## OpenRF v0.2.334 — Phase 0M backend optimization

- Optimize bounded observation list conversion without omitting any columns or changing ordering; consolidate exact statistics into one read snapshot. Read inserted observations and captures by ID in the same write transaction, eliminating redundant connections and capture-history scans. Add idempotent session lookup indexes; preserve existing rows and response contracts. Defer bundled QR table imports until a validated guest QR request. Add six regression tests and matched baseline/optimized benchmark reports; see [validation](docs/RELEASE_0.2.334_TESTS.md). No new dependencies or changes to API paths, response schema or security policy.

## OpenRF v0.2.333 — Phase 0M performance baseline

- Add a dependency-free, isolated Linux backend benchmark for fresh startup, idle CPU/RSS, SQLite reads and writes, authenticated HTTP response latency and shutdown. Compare default and reduced-service profiles with deterministic synthetic data, fresh subprocesses and JSON results. Add benchmark contract regression tests and a small CI correctness smoke run without timing thresholds. No runtime optimization, feature, schema or dependency changes; see [methodology](docs/PHASE_0M_PERFORMANCE.md) and [validation](docs/RELEASE_0.2.333_TESTS.md).

## OpenRF v0.2.332 — Phase 0L contributor and maintenance documentation

- Add contributor, developer, private API, driver integration, dependency/redistribution and backup/troubleshooting guides. Generate a static route inventory from literal declarations and check drift in shared preflight. Update documentation navigation and staged release inclusion; preserve historical documentation, roadmap and application behavior. Planned 0L implementation delivered; fresh CI and external license/installer validation remain open. See [validation](docs/RELEASE_0.2.332_TESTS.md).

## OpenRF v0.2.331 — Phase 0L documentation foundation

- Replace the accumulated README and architecture front pages with current guides; preserve both original files byte-for-byte as historical snapshots. Add a root roadmap linked to the original expansion plan, feature inventory, documentation index and Android archive entry point. Record operator-confirmed v0.2.330 CI result and outstanding validation boundaries. Include new root docs in cumulative archive staging; no application behavior, schema, dependency or test-gate change. See [validation](docs/RELEASE_0.2.331_TESTS.md).

## OpenRF v0.2.330 — Phase 0K offline vector worker compatibility

- Resolve root-relative local vector resource requests to absolute same-origin URLs before MapLibre dispatches them to blob-based workers. Preserve external URLs, ordinary HTTP authentication, CSP, offline tiles, and the actual rendered-feature gate. Add regression coverage for URL resolution and bounded CI map failure diagnostics; no simulated tiles or skipped browser tests. The v0.2.329 CI log shows a rendered-feature timeout; the relative worker URL issue is verified independently, but the full browser result still requires CI confirmation. See [validation](docs/RELEASE_0.2.330_TESTS.md).

## OpenRF v0.2.329 — Phase 0K coverage regression protection

- Add 19 deterministic coverage-gate, credential, response-policy, database transaction/recovery and receive-worker failure tests; use disposable SQLite fixtures and mock the encryption boundary where appropriate. Enforce conservative aggregate and critical-module combined branch/statement coverage floors in the existing coverage runner without repeating the suite in CI. No runtime or schema changes; retain all browser and quality gates. Planned 0K implementation delivered, CI validation pending. See [validation](docs/RELEASE_0.2.329_TESTS.md).

## OpenRF v0.2.328 — Phase 0K settings and responsive browser checks

- Extend Chromium tests to local online-address and blank browser-tab preferences, actual opaque preview isolation, real Hardware tab scroll restore/reset, keyboard navigation and drawer focus/inert behavior at 800×600 and permanent sidebar at 1600×900. Reject invalid credentials in HTTP preflight. Preserve all previous 1280×800 map/security gates. No runtime or schema changes. Rendered CI validation pending; see [validation](docs/RELEASE_0.2.328_TESTS.md).

## OpenRF v0.2.327 — Phase 0K map workspace browser tests

- Extend the authenticated Chromium smoke test to real bundled offline vector features (software WebGL) and explicit no-WebGL touch fallback; test essential map controls at 1280×800, destination search, offline tools, observation dialog cancellation, map layer reload persistence and workspace switching. Extend HTTP preflight to offline map style, tiles and glyphs. Keep prior security, error and mutation gates. Local HTTP and targeted regression checks pass; rendered browser confirmation remains pending. No application or schema change. See [validation](docs/RELEASE_0.2.327_TESTS.md).

## OpenRF v0.2.326 — Phase 0K browser harness correction

- Replace Playwright 1.57's service-worker blocking init script with a test-only registration guard that never reads the sandboxed navigator getter. Keep opaque-origin iframe sandbox, real browser CSP checks, request restrictions and uncaught exception gate unchanged. Assert no service workers start or remain registered and exercise the guard in Chromium and Node. No application behavior or schema changes. See [validation](docs/RELEASE_0.2.326_TESTS.md).

## OpenRF v0.2.325 — Phase 0K CI runner compatibility

- Pin both Python test matrix legs to Ubuntu 24.04 to avoid the reported Playwright 1.57 Chromium dependency installation failure on Ubuntu 26.04. Keep browser installation, rendered tests, coverage, quality gates and developer tool versions unchanged. Optional Debian runner unchanged. No application logic or schema changes; Phase 0K remains underway pending rendered CI confirmation. See [validation](docs/RELEASE_0.2.325_TESTS.md).

## OpenRF v0.2.324 — Phase 0K browser and coverage foundation

- Add pinned optional Playwright/coverage development tools, disposable authenticated loopback Chromium smoke tests at 1280×800 with fine pointer and touch emulation, and independent HTTP preflight. Test workspace navigation, tab reload persistence, module status, local assets and browser CSP. Local HTTP checks pass; actual rendering blocked by managed Chromium policy, CI confirmation required.
- Measure first-party Python statement/branch coverage in the existing Python 3.11 CI unit-test stage, retaining the 3.14 suite and all existing gates; run browser gate on 3.11 only. No runtime dependencies, features or schema changes. Phase 0K remains underway. See [browser and coverage contract](docs/PHASE_0K_BROWSER_COVERAGE.md).

## OpenRF v0.2.323 — Phase 0J CI parser compatibility

- Resolve the Ruff 0.11.13 syntax diagnostic reported in GitHub Actions run #241 by splitting the preview-slot regression test setup into separate statements and renaming its `match` mock to `camera_match`. Test assertions, application behavior, pinned tools and lint/type gates remain unchanged. Local Ruff/mypy execution remains unavailable; CI confirmation required. See [validation](docs/RELEASE_0.2.323_TESTS.md).

## OpenRF v0.2.322 — Phase 0J Debian packaging checks

- Inspect Debian payloads without installation; check the actual 64-bit ELF machine, executable permissions, backend version, dependency groups, required notices, safe paths and internal links. Compare managed app files and notices with source when building via the existing launcher.
- Include map/third-party notices and existing data-license texts in Electron installer resources; correct outdated bundled-asset descriptions. No claim of completed redistribution review.
- Add opt-in amd64/arm64 Debian build jobs on manual GitHub workflow dispatch (no new default push build jobs). Synthetic Debian archives exercise both architecture checks without running Electron. Actual installer builds, Ruff/mypy execution and target-platform testing remain pending. See [Phase 0J](docs/PHASE_0J_PACKAGING.md).

## OpenRF v0.2.321 — Phase 0J developer quality and release validation

- Add pinned developer-only Ruff/mypy and packaging tools, conservative first-party lint rules and strict type checking for the router and response policy modules. Run on the Python 3.11 CI leg; no mandatory runtime dependencies or mass formatting. Actual Ruff/mypy execution remains pending (unavailable locally).
- Synchronize frontend cache keys, generated HTML, Electron root versions and bundle example from the canonical Python version. Current-version regression fixtures use that version dynamically; keep archived Android and historical release records unchanged.
- Harden complete ZIP validation against invalid Windows paths, collisions, reserved/private artifact names, invalid manifests and inconsistent release identifiers; validate required source, metadata and frontend inventory. Publish the archive atomically only after successful verification; CI exercises repeatable staged builds. No application behavior, data schema or hardware changes. Phase 0J remains underway. See [Phase 0J](docs/PHASE_0J_PACKAGING.md).

## OpenRF v0.2.320 — Phase 0J packaging foundation

- Add standard Python package metadata with Python >=3.11, zero mandatory runtime dependencies, optional extras for existing integrations, and a local `openrf` entry point. Keep the cumulative ZIP and source launchers unchanged.
- Make GitHub and local testing share one preflight, including tests/tools compilation, best-effort minimum grammar checks, generated HTML and Electron syntax. Add offline temporary wheel build/content/installed-server smoke check; exclude Python build artifacts from ZIP. No wheel publication, new runtime dependency, application behavior or schema change. See [Phase 0J](docs/PHASE_0J_PACKAGING.md).

