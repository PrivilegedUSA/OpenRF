# Phase 0P — external review remediation

**Current decision (v0.3.0):** planned foundation development batches closed; the operator confirmed v0.2.350 installation and CI and deferred an additional independent review. See the [current milestone decision](PHASE_0P_ACCEPTANCE.md). The following is the historical scope and evidence; outstanding native and physical validation remains open.

The operator approved this extension following the independent review of v0.2.341. The original Phase 0A–0N planned implementation remains delivered; milestone acceptance and feature expansion are paused. The [expansion roadmap](EXPANSION_ROADMAP.md) is unchanged. These versions are working estimates, not a promise to skip corrections or testing.

| Batch | Target | Scope | Status |
|---|---|---|---|
| 0P-A | 0.2.342 | Guest sharing availability, admission, authorization ordering, storage recovery and shutdown | Implemented; local evidence in [release record](RELEASE_0.2.342_TESTS.md); CI pending |
| 0P-B | 0.2.343 | TLS default, explicit HTTP opt-in, certificate time/trust, cipher policy and suspend-aware expiration | Implemented; local evidence in [release record](RELEASE_0.2.343_TESTS.md); CI and real guest-device validation pending |
| 0P-C | 0.2.344 | Native Kiwix isolation, parent lifetime, IPv6 procfs portability, archive identity and browser restrictions | Implemented with conservative feature gates; [release record](RELEASE_0.2.344_TESTS.md); native and kernel validation required |
| 0P-D | 0.2.345–346 | Backend validation exceptions, privacy-safe diagnostics, broad catches and early dispatch/route handling | Central implementation delivered; [validation and residual audit](RELEASE_0.2.345_TESTS.md); [route-local follow-up](RELEASE_0.2.346_TESTS.md) delivered; residual domain diagnostics and CI pending |
| 0P-E | 0.2.347 | Feature-specific frontend event bindings | Implementation delivered; [release evidence](RELEASE_0.2.347_TESTS.md); fresh CI pending |
| 0P-F | 0.2.348 | Safe rendering, HTML sink audit and validated static resource manifest | Implementation delivered; [review and validation](RELEASE_0.2.348_TESTS.md); rendered browser and CI pending |
| 0P-G | 0.2.349 | Incremental lint/type coverage and critical-module checks | Configuration and regression gates expanded; [validation record](RELEASE_0.2.349_TESTS.md); pinned-tool execution pending |
| 0P-H | 0.2.350 | Repository hygiene, historical documentation organization and final validation | Implementation delivered; [acceptance report](PHASE_0P_ACCEPTANCE.md); [validation record](RELEASE_0.2.350_TESTS.md); CI/operator gates pending |

## Review finding disposition

| Review finding | Batch / decision |
|---|---|
| C1 slow request slot exhaustion | A: bounded total header time and bytes, per-IP and global limits; not a general DoS guarantee |
| C2 transient DB/I/O failure permanently revokes share | A: fail closed with temporary pause, recover only after fresh validation; definite configuration/identity mismatch irrevocably revokes |
| C3 pre-auth database work | A: authentication precedes session/storage validation for guest GET/POST; monitor independently checks storage |
| C4 orphaned Kiwix, C5 missing tcp6 | C: pipe-supervised direct reader termination verified after parent SIGKILL; missing tcp6 accepted only when IPv6 socket family unsupported |
| P1/P2 native isolation and unauthenticated loopback | C: Landlock ABI 4+ launch policy, no automatic downgrade, guest browsing disabled by default; actual enforcement/native compatibility and unauthenticated loopback remain open |
| P3/P4/P5 TLS trust/default/time/ciphers, P8 suspend time | B: HTTPS default and literal cleartext consent, modern TLS 1.2 policy, skew-tolerant session certificate dates, suspend-aware Linux expiration; self-signed trust requires independent verification, real devices pending |
| P6 preview CPU | A: one shared guest preview slot; no CPU isolation or resource-quota guarantee |
| P7 per-guest identity | Deferred to Phase 7, separate threat model |
| P9/P11 native archive identity and active content | C: indexed read-only descriptor alias, ctime-sensitive identity, script/form-disabled native frame; real archive compatibility and external passive resources pending |
| P10 guest exception logging | A: generic rate-limited unexpected-worker log, no raw path/peer/error text |
| A1 guest DB coupling | A: one read-only short-timeout settings check after auth, nonblocking inventory lock admission, retain descriptor/revision checks; authenticated file and native-reader DB coupling not eliminated |
| A2 maintainability | D/G: incremental audit and typing; avoid unrelated churn in A |
| A3 route dispatch | D |
| A4 shutdown retry | A: retry incomplete drain/reader close while process is running; uninterruptible I/O and process death not solved |

The reviewer reported a clean rerun after restoring omitted map data and temporarily tolerating missing IPv6 procfs in a throwaway copy. That is external evidence, not our CI result or a patch already present. Keep the map asset and verify the C5 correction in C.

## Exit conditions

Complete one subphase at a time, preserve existing data and test contracts, document fresh local and CI evidence, and review remaining critical defects before the proposed v0.3.0 milestone. Phase 1B resumes only after acceptance. Per-peer credentials, cryptographic pairing, distributed synchronization and write access belong to Phase 7. Real LAN/hotspot, native Kiwix, Windows rollback, Electron/Debian, ARM64, physical-device and redistribution validation remain separately tracked.
