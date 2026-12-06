# Phase 0 — Architecture, Security & Stability

**Current decision (v0.3.0):** planned foundation development batches closed; the operator confirmed v0.2.350 installation and CI and deferred an additional independent review. See the [current milestone decision](PHASE_0P_ACCEPTANCE.md). The following is the historical scope and evidence; outstanding native and physical validation remains open.

Approved December 4, 2026. Incrementally strengthen the existing Linux application, not rewrite it. Pause the expansion roadmap after Field Toolkit 1A while foundational work proceeds. Preserve the existing APIs, appearance, installed settings, private data, databases, and cumulative updater format. Existing Kiwix troubleshooting is still open; no native Kiwix success is claimed. No feature deletion, large framework, or LAN exposure of the private API.

| Subphase | Work | Status |
|---|---|---|
| 0A | Baseline regression tests and known defects | v0.2.270: camera diagnostic race corrected; remaining known issues tracked below |
| 0B | Central route registry, method/path precedence and shared request metadata | v0.2.274: exact/full-match registry, shared JSON limits and early POST stage now include specialized binary uploads |
| 0C | Domain endpoint extraction in small batches, preserving response contracts | v0.2.276: all domain API branches registered (250 exact + 58 patterns across 17 modules); no route imports the central server. Native Kiwix troubleshooting remains separate and open. |
| 0D | Shared frontend utilities and API client | v0.2.277: all explicit first-party fetch calls use shared transport; 21 additional JSON adapters and both remaining duplicate HTML escaping helpers consolidated; specialized raw response handling retained. Software gates recorded in release notes. |
| 0E | Modularize JavaScript and HTML incrementally | v0.2.293: 579-line app shell, 23 .mjs files plus nine dual-use helper module scripts; explicit 304-name workspace contract, ordered script inventory and 98 HTTP asset checks. Classic feature scripts intentionally retain scoped IIFEs and existing namespace APIs; state migration reserved for 0F. Rendered software browser gate subsequently passed in v0.2.330 CI (operator confirmed); native/physical validation remains separate. |
| 0F | Shared state and event lifecycle | v0.2.296: 118 initial state fields centralized, including eight former shared bindings; all 30 browser storage calls centralized; lifecycle dispatch and ownership documented. Software implementation and applicable automated regressions complete; the v0.2.330 rendered CI gate subsequently passed (operator confirmed). |
| 0G | Local authentication, CSRF and CSP hardening, private/public service separation | v0.2.303: strengthened IPv4/IPv6 Kiwix listener verification and optional launch policy disables managed native Kiwix across admin, guest and AI use. Retain prior authentication, response policies and native frame restrictions. v0.2.337 returns to 0G: allowlisted subprocess environment, Linux no-new-privileges and visible unauthenticated-reader warning; synthetic child lifecycle tests pass. Authenticated native viewing, real native Electron/Kiwix compatibility and stronger isolation remain open; 0G not complete. See [security](PHASE_0G_SECURITY.md). |
| 0H | Thread safety, error handling, privacy-safe diagnostics and resource lifetime audit | v0.2.313: planned worker/connection ownership batches delivered through surveillance timers, schedule cleanup and library migration/Kolibri. v0.2.338: traced both recurring SQLite warnings to two vector-map test fixtures and corrected explicit closure; protected six connection setup paths and tracked both catalog refresh workers during shutdown. Software follow-up delivered; fresh CI, cooperative shutdown limits and native/target validation remain. See [resource audit](PHASE_0H_RESOURCE_AUDIT.md). |
| 0I | Optional feature module lifecycle and dependency management | v0.2.319: startup-only implementation complete; 34 registered services, 27 startup-disable IDs, validated ownership and sealed registration. Individual and all-disabled startup checks and full software regression passed. Native/browser and hardware validation, measured memory savings and deferred 0G/0H issues remain open. |
| 0J | Standard packaging and development tooling, linting and type checking | v0.2.323: first CI Ruff diagnostic addressed without weakening gates; Debian payload checks and optional installer jobs retained. User confirmed v0.2.323 CI passed (December 5, 2026); planned tooling implementation complete. Native installer builds, target-platform and redistribution validation remain outstanding. |
| 0K | Automated browser tests, target 1280×800 and coverage measurement | v0.2.329: all four planned implementation batches delivered: Chromium smoke, offline map/fallback, settings/scroll/responsive checks, risk-focused backend regression tests and initial coverage floors. Operator confirmed v0.2.330 CI passed after the offline vector-worker URL correction. Planned 0K software gate complete; local browser policy still prevents independent local rendering. See [0K contract](PHASE_0K_BROWSER_COVERAGE.md). |
| 0L | Documentation/archive and repository hygiene | v0.2.331: current README, index, architecture and feature inventory; root roadmap links to preserved expansion plan. v0.2.332: contributor/developer/API/driver and recovery guides, generated route inventory with drift check, dependency and redistribution review checklist. Planned 0L documentation implementation delivered; fresh CI pending. Actual third-party redistribution clearance and external installation checks remain open. |
| 0M | Performance, memory, power and long-running reliability testing | v0.2.333: disposable Linux benchmark harness and measured baseline; v0.2.334: bounded observation reads, consistent statistics, insert readback, session indexes and on-demand QR loading; v0.2.335: idle coverage poll gating, event-driven map attachment and linear message-history indexing for contact sorting; v0.2.336: bounded endurance and resource monitoring, repeated authenticated HTTP reads, persisted synthetic writes and integrity checks; 4 of 4 planned implementation batches delivered. Fresh CI, longer-duration and representative large-dataset workloads, rendered frontend performance, target-device and power measurements remain. See [performance methodology](PHASE_0M_PERFORMANCE.md). |
| 0N | Full release validation, regression and compatibility checks | v0.2.341: all three planned batches delivered; populated-data/migration and clean installed-wheel offline CLI/recovery tests retained; final HTTP boundary and request-log privacy tests added. Fresh CI, operator acceptance and native/Windows/target tests remain. See [release validation](PHASE_0N_RELEASE_VALIDATION.md) and [completion assessment](PHASE_0_COMPLETION.md). |

## Reconciled baseline (v0.2.290)

The separate v0.2.289 Survival Library and v0.2.280 architecture branches were merged from their shared v0.2.268 ancestor. The route registry now includes 283 exact routes and 58 patterns. Phase 0E remains underway; no subsequent subphase was started. See [branch reconciliation](BRANCH_RECONCILIATION.md).

## Sequential development rule (v0.2.276)

One subphase per cumulative patch. Close its architecture and applicable software-test gates before starting the next; if more work is required, stay in that subphase. Existing partial 0D and 0E work is retained, not extended in the 0C patch. Physical and native Kiwix verification remain separately tracked.

## Architecture guardrails

- Retain loopback-only private API, host/origin/fetch metadata protections, endpoint body-size limits and redacted logging. No loosening controls during endpoint extraction. Keep radio transmission and hardware safety interlocks intact.
- Before migrating a route, capture its HTTP method/path matching, query and body rules, statuses, response schema, side effects and security requirements. Preserve matching precedence, especially static, streaming, binary upload/download and parameterized routes. Fail closed for unknown routes and unsupported methods.
- Extract one domain at a time. Use standard library Python and native browser modules where practical; do not introduce a runtime dependency merely for code organization. Preserve existing test entry points and launcher compatibility.
- Separate future public hotspot portal from the administrative API and private data. Pairing, opt-in sharing and least-privilege permissions precede any remote access. Local authentication is default-enabled since v0.2.297; remote administration is not supported.
- Do not remove the bundled Amador/Calaveras map until a replacement offline distribution path and test fixtures are validated. Preserve release history while reorganizing documentation.
- CI and local regression results are software evidence only. Physical Pi, touchscreen, camera, radio, Wi-Fi and power tests remain separate.

## Deferred 0G gate (v0.2.304)

User approved moving to 0H with native Kiwix authentication unresolved. This is an explicit sequencing exception, not security completion. Native Kiwix remains unauthenticated on loopback in normal mode; `OPENRF_DISABLE_NATIVE_KIWIX=1` disables managed reader processes. Actual Electron and browser security policy validation and stronger native service isolation remain open. Do not expose the private administrative API to the LAN.

## Known issues and follow-up

- Camera probe: original code wrote its HTTP response before releasing the single diagnostic slot. A deterministic test demonstrates the old lock state at response time. The fix releases the slot after diagnostic work and before response serialization/writing. Genuine concurrent probes remain rejected. The exact original intermittent client-observed 429 is not required to reproduce the ordering defect.
- The independent review omitted the bundled map database. Compare full-fixture baseline before attributing any reported navigation or vector map failure to code.
- Kiwix native-reader troubleshooting remains unresolved; not changed by 0A.
- Python 3.13 test output includes SQLite ResourceWarnings; audit connection lifetime in 0H rather than suppressing warnings. No broad exception changes in this patch.
- No new local authentication or CSP policy in 0A. Implement with launcher, API, local reader and browser compatibility tests in 0G. Do not expose the API to a LAN/hotspot in the meantime.

## Exit gates

Each cumulative bundle must pass source compilation, applicable regression tests and ZIP validation; disclose failures, skipped or incomplete suites. Before declaring Phase 0 complete, require stable API/launcher behavior, migration and data preservation checks, security negative tests, browser layout and performance validation, and a clear list of physical tests still outstanding. Keep feature work separate from refactors so regressions are attributable.

## Deferred 0H gate (v0.2.314)

User approved beginning 0I. The intermittent SQLite warnings and native/blocked-operation lifecycle validation remain unresolved; see [resource audit](PHASE_0H_RESOURCE_AUDIT.md).

## Final planned development batch (v0.2.341)

See the [Phase 0 completion assessment](PHASE_0_COMPLETION.md) for the implementation inventory, residual security/validation gates and scoped milestone acceptance. No automatic Phase 1B transition or v0.3.0 version bump; native isolation remains open.

## External review extension (v0.2.342 onward)

The operator approved [Phase 0P](PHASE_0P_EXTERNAL_REVIEW.md), an eight-batch remediation plan after independent review. Do not resume expansion or assign v0.3.0 until the applicable remediation and acceptance gates are reviewed.
