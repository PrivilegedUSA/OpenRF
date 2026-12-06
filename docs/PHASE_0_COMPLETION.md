# Phase 0 completion assessment — v0.2.341

**Current decision (v0.3.0):** planned foundation development batches closed; the operator confirmed v0.2.350 installation and CI and deferred an additional independent review. See the [current milestone decision](PHASE_0P_ACCEPTANCE.md). The following is the historical scope and evidence; outstanding native and physical validation remains open.

**Historical status at v0.2.341: final originally planned software batch delivered; milestone acceptance pending.**

Subsequent decision: the operator approved [Phase 0P external review remediation](PHASE_0P_EXTERNAL_REVIEW.md) before milestone acceptance or resuming expansion.
This is a local-development release candidate for the existing Linux/WSL source application, not a certified secure appliance or a native installer release. Phase 0 temporarily paused the expansion plan after Field Toolkit 1A (v0.2.269). The original [expansion roadmap](EXPANSION_ROADMAP.md) is unchanged. The proposed v0.3.0 version has not been assigned to this bundle.

## Foundation review

| Subphase | Delivered evidence | Residual gate |
|---|---|---|
| 0A | Baseline test suite and known camera diagnostic ordering fix | Fresh regression results |
| 0B | Central exact/full-match router, staged binary POST and JSON limits | Fresh regression results |
| 0C | Domain endpoint extraction; current inventory 342 routes | Fresh route inventory and contract tests |
| 0D | Shared frontend transport and utilities | Fresh rendered browser and JS checks |
| 0E | Modular HTML and JavaScript with explicit workspace contracts | Fresh rendered browser and generated-asset checks |
| 0F | Shared state, storage and lifecycle ownership | Fresh rendered persistence checks |
| 0G | Per-launch local auth, response policy, separate guest service, native reader hardening, negative HTTP tests | Native Kiwix isolation remains open; Electron/target checks remain open; no LAN administrative exposure |
| 0H | Request drain, tracked service lifecycle and resource-ownership fixes, traced SQLite warnings corrected | Cooperative shutdown limits and extended target workloads |
| 0I | Startup-only optional feature registry and reduced-service profile | Native optional dependency combinations |
| 0J | Pinned tools, version sync, deterministic ZIP, wheel and Debian payload verifiers | Real Debian builds/installation, ARM64, redistribution review |
| 0K | Chromium smoke, map/fallback, settings/scroll/layout and branch coverage gates | Fresh CI (last operator-confirmed baseline v0.2.330) |
| 0L | Current developer, contributor, architecture, API, driver, data and roadmap documents | Ongoing documentation accuracy and third-party clearance |
| 0M | Reproducible benchmarks, observation and frontend operation-count improvements, bounded endurance tests | Target performance, battery and representative large data; no general startup improvement claimed |
| 0N | Populated-data migration, installed offline CLI, recovery and final security/acceptance review | Fresh CI, actual operator acceptance, Windows/native/target checks |

The table is an implementation inventory, not 14 independent certifications. See [Phase 0 roadmap](PHASE_0_ROADMAP.md), [security](PHASE_0G_SECURITY.md), [resource audit](PHASE_0H_RESOURCE_AUDIT.md), [performance](PHASE_0M_PERFORMANCE.md), [release validation](PHASE_0N_RELEASE_VALIDATION.md) and the [v0.2.341 validation record](RELEASE_0.2.341_TESTS.md) for scope and actual results.

## Security and privacy review

| Boundary | Evidence / decision |
|---|---|
| Private HTTP administration | IPv4 loopback bind; per-launch owner-only credentials; health and approved static assets intentionally public on loopback. Each of 283 private exact declarations and a concrete witness for each of 58 pattern declarations is exercised with missing credentials and cross-site metadata. Denial precedes dispatch (including early binary POST). This is not exhaustive fuzzing. |
| Browser policy | Existing shell/non-shell CSP, frame denial and no-store private responses; HTTP-only checks and existing CI browser tests retained. Do not relax sandboxing to pass tests. |
| Static assets and diagnostics | Explicit paths only; new negative tests reject private/static aliases. The private handler logs only registered API domains or an unknown category and recognized methods; raw HTTP parser error strings are no longer logged. This is focused request-log redaction, not comprehensive audit-log or crash-report sanitization. |
| Public/guest service | Separate, explicit selections, short-lived independent credentials and read-only guest endpoint; no administrative route sharing. HTTP guest traffic is not encrypted; TLS uses temporary self-signed certificates. Not a general public hotspot service. |
| Native reader | Kiwix loopback listener lacks native auth. Child environment and privilege hardening do not isolate filesystem or network access. Keep native Kiwix disabled for sensitive deployments (`OPENRF_DISABLE_NATIVE_KIWIX=1`), pending a validated authenticated/isolation architecture. This setting does not control independently launched readers. |
| Native browser and OS | Electron credential/frame restrictions have software tests; actual Electron and private-network DNS/IP filtering are not fully validated. No protection promised against malicious same-user/root processes, browser extensions or OS-level forwarding. Do not run as root or port-forward the private API. |
| Storage and backup | Data stays local by default; source bundles exclude reserved paths. Optional encrypted backup tests cover the primary SQLite database, not every external dataset. Protect separate stores, archive files, map datasets and recordings. |
| External services and devices | Online tiles/search/downloads and selected network/hardware services have explicit operational requirements. No claim of zero external traffic when those features are enabled. Real native tools, radio equipment and physical network conditions remain unverified. |

No third-party penetration test, vulnerability database scan, dependency-wide SBOM certification, native isolation test, or exhaustive privacy audit was performed. The [dependency inventory](DEPENDENCIES.md) lists outstanding notices and redistribution questions. A successful source archive build is not clearance for public redistribution.

## Phase 0P follow-up (v0.2.350)

The original assessment above describes v0.2.341. See the [consolidated external-review acceptance report](PHASE_0P_ACCEPTANCE.md) for current security controls, remaining risks and milestone gates.

## Acceptance gates for the proposed milestone

For a **local Linux/WSL development milestone** (not a public appliance release):

1. Verify this cumulative ZIP and install it through the existing updater. Confirm actual CI for this version passes both Python legs, coverage floors, lint/types, rendered browser, package and restart checks. Do not infer success from an older workflow.
2. Confirm on the operator's installation that existing private data and settings remain intact; launch, log in, reload, switch workspaces, open an offline map, stop/restart, and check the retained data. Use a separate disposable installation for updater rollback/failure tests, never deliberately corrupt live records. See [backup and troubleshooting](BACKUP_AND_TROUBLESHOOTING.md).
3. Explicitly acknowledge native Kiwix isolation, actual Windows updater rollback, native Electron, cooperative shutdown limits, optional integrations, large real datasets and target performance as residual validation items. Keep the administrative listener local; disable managed Kiwix if its unauthenticated access is unacceptable. Do not advertise unverified capabilities. A failed applicable software gate requires correction before milestone acceptance.
4. If the operator accepts this scoped milestone, record the decision and bump the version using normal cumulative release tooling. Otherwise retain the current development baseline and fix or validate the outstanding gates. Do not silently mark 0G fully complete.

For **public installers or a portable field-device release**, additionally require actual native builds, installation/startup on each advertised architecture, dependency and redistribution clearance, Raspberry Pi OS and touchscreen tests, real driver and radio compatibility, power/battery and longer-duration workload checks, and verified security boundaries for every enabled service. No public release authorization is implied here.

## Transition to expansion

After the scoped milestone is accepted, resume **Phase 1B — Field Toolkit** rather than restarting Phase 1 or renumbering the original plan. The remaining integration is location/time/terrain and validated compass where available; see [Field Toolkit](FIELD_TOOLKIT.md) and [expansion roadmap](EXPANSION_ROADMAP.md). Keep one subphase per cumulative release, preserve existing contracts and test new behavior through the Phase 0 gates. Record residual Phase 0 work separately so that feature expansion does not turn deferred risks into completed claims.
