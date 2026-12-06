# Phase 0P — external review remediation and milestone acceptance

Baseline v0.2.350. All eight planned implementation batches delivered in nine cumulative patches; this is not a security certification or a declaration that all validation gates passed. The [original Phase 0 assessment](PHASE_0_COMPLETION.md), [external review findings](PHASE_0P_EXTERNAL_REVIEW.md) and [expansion roadmap](EXPANSION_ROADMAP.md) remain authoritative for historical scope.

| Batch | Release evidence | Residual gate |
|---|---|---|
| A | [0.2.342](RELEASE_0.2.342_TESTS.md) | Real LAN availability, resource exhaustion beyond bounded per-IP controls |
| B | [0.2.343](RELEASE_0.2.343_TESTS.md) | Independently verify self-signed fingerprint; actual device clocks and suspend/resume |
| C | [0.2.344](RELEASE_0.2.344_TESTS.md) | Actual Landlock enforcement and native Kiwix compatibility; unauthenticated loopback remains; not a comprehensive sandbox |
| D | [0.2.345](RELEASE_0.2.345_TESTS.md), [0.2.346](RELEASE_0.2.346_TESTS.md) | Residual domain worker diagnostics; local error catches and fault containment require ongoing review |
| E | [0.2.347](RELEASE_0.2.347_TESTS.md) | Actual rendered browser behavior and shared bindings |
| F | [0.2.348](RELEASE_0.2.348_TESTS.md) | Context-specific HTML audit is not exhaustive XSS testing; new manifest protects explicit resource exposure |
| G | [0.2.349](RELEASE_0.2.349_TESTS.md) | Actual pinned Ruff/mypy execution; full suite and all eight coverage floors passed in that local run |
| H | [0.2.350](RELEASE_0.2.350_TESTS.md) | Fresh final CI and operator acceptance; actual updater deletion/rollback not exercised here |

## Operator decision — v0.3.0

The operator reported that v0.2.350 installed cleanly and passed GitHub CI, then explicitly chose to skip the additional independent review for now and resume expansion rather than enter another general revision cycle. This is scoped acceptance to close the **planned development batches**, not evidence that every validation item below is satisfied. v0.3.0 contains only version identifiers and current status/release documentation. No security policy, API, database, runtime dependency or feature change is included.

| Item | Disposition |
|---|---|
| v0.2.350 local regression, packaging and coverage | Passed per [release record](RELEASE_0.2.350_TESTS.md) |
| v0.2.350 operator installation and GitHub CI | Confirmed by operator; workflow logs not independently inspected for this decision |
| Detailed installed feature/data smoke test | Not separately confirmed |
| Additional independent review | Explicitly deferred, not passed |
| Planned Phase 0/0P work | Closed for development sequencing |
| Native Kiwix and other environment/physical checks | Outstanding; existing restrictions remain |
| v0.3.0 installation and GitHub CI | Pending operator confirmation; baseline CI does not certify this new version |
| Phase 1B | Next feature batch; continue normal quality/security gates |

The following is the original checklist retained for transparency. It is not a claim that unchecked items were completed.

## Original acceptance checklist (local development milestone)

- [x] v0.2.350 cumulative archive verified locally; installation and GitHub CI passed as reported by the operator. Individual workflow logs were not independently inspected. v0.3.0 requires fresh confirmation.
- [ ] Confirm existing private data and settings survive installation, authentication, refresh, tab switches, map rendering and restart. Verify existing Survival Library behavior with native Kiwix disabled or only under a validated supported isolation configuration. Do not enable guest native ZIM browsing merely to bypass a failed test.
- [ ] Additional independent review of v0.2.350: explicitly deferred by operator. Address significant defects as discovered.
- [x] Operator accepted the scoped development milestone with residual limitations retained. Retain `OPENRF_DISABLE_NATIVE_KIWIX=1` when its isolation cannot be validated or its unauthenticated local access is unacceptable. No unsafe compatibility override for untrusted archives. Guest native browsing remains disabled by default; downloads of deliberately shared archives remain available.
- [x] Operator requested v0.3.0 through the ordinary cumulative release process, then Phase 1B. Delivery does not constitute installation, CI success or security approval.

## Deferred work and release boundaries

Native Kiwix authentication, comprehensive filesystem/network/process isolation, actual Windows updater rollback/deletion behavior (especially the moved docs), native Electron and Debian installs, ARM64 and Raspberry Pi OS, touchscreen and physical receiver/hardware operation, actual hotspot operation, battery/runtime and long-duration large-data workloads, dependency and redistribution clearance remain open. A public release or appliance requires validation of every advertised platform and enabled service; no public redistribution or production-readiness claim is made here.

Phase 7 per-peer credentials, device pairing, scoped authorization, signed manifests, replication, distributed synchronization and write APIs remain deferred to their own threat model. Existing local administrative API remains loopback-only. Temporary guest sharing is separate and opt-in. The self-signed certificate must be verified independently; explicit HTTP consent exposes traffic in cleartext. Neither connection limits nor Landlock alone establish complete isolation or denial-of-service protection.

Phase 1A remains delivered; Phase 1B is the next feature-development batch after v0.3.0. The expansion roadmap is preserved unchanged.
