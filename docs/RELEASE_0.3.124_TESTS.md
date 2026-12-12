# OpenRF v0.3.124 — Phase 15K

Base v0.3.123. See [offline release guide](OFFLINE_RELEASE_UPDATES.md) and [platform plan](PLATFORM_IMPROVEMENTS.md). Initial optional signed software release verification and private staging. Existing Windows updater, ZIP format, live data, HTTP routes and database schemas are unchanged. No official production signing key or official signature is included.

## Validation

- Baseline v0.3.123 cumulative ZIP passed the existing complete release validator (1,726 entries).
- Final focused offline-release suite: 23/23 tests passed. Synthetic fixtures cover invalid and missing pins/signatures, modified metadata, same-size tampering, truncation and appended bytes, replay and numeric version floor, malformed/oversized/duplicate metadata, symlinks, no overwrite, private staging, cleanup, missing crypto, encrypted key prompt and authenticated unsafe ZIP rejection. Small fixture tests use the existing structural validator in its incomplete-fixture mode.
- Full cumulative candidate rehearsal: disposable Ed25519 key, encrypted private PEM and actual hidden PTY passphrase prompt, complete ZIP validation, signature verification and private staging through CLI using a trusted verifier fixture with a synthetic 0.3.123 version floor. Staged ZIP and signature byte-for-byte matched; actual v0.3.124 CLI refused replay of its installed version. Test key and sidecar discarded, no publisher authenticity claim.
- All 313 JavaScript suites, application JS and shell syntax checks passed.
- Synthetic upgrade from 0.3.123: 14 snapshot sections, six SQLite databases at each stage, two verified restarts; no Windows updater execution.
- Isolated Chromium Storage-panel layout: all 12 combinations of 1280x800, 1920x1080 and 390x700 across four themes passed; not authenticated full-application testing.
- 591 Python compilation/grammar checks, generated HTML and appearance CSS, release identifiers, route inventory and documentation history/link checks passed (1,521 local links).
- Local offline wheel build, 387 byte-matched package files, metadata/licenses, installed authenticated loopback startup and default/reduced CLI smoke checks passed. Optional verifier is a source-checkout tool, not an installed wheel command.
- Existing optional cryptography CI job now includes focused offline release tests. CI has not been executed here.
- Full Python regression first run: 1,807 tests, 1,802 passed, 3 skipped, 2 failures, no errors (324.887 seconds). One failure was the existing packaging test's exact optional-extra list missing the new offline-update extra; updated the assertion and added a cryptography dependency assertion. The other was an existing wireless-channel test racing the server's scan-lock release after the HTTP response. The test now waits for lock release before testing cooldown and utilization, preserving the original 409 busy and 429 cooldown expectations; production wireless behavior is unchanged.
- Post-correction targeted reruns: all 3 packaging tests passed, all 4 wireless-channel tests passed in each of five consecutive runs, and all 23 offline-release tests passed. All 15 existing release-tool tests also passed. A second full Python regression was not run after these test-only corrections; final whole-suite green status is not established.
- Deterministic ZIP packaging, complete archive manifest/CRC and baseline source-preservation checks passed: 1,730 entries, including all 1,726 prior archive entries.

## Limits

No automatic install, extraction, trusted key provisioning, publisher key, durable rollback counter, revocation service, or mandatory installer enforcement. The version floor is based on the trusted installed verifier and an optional higher operator-controlled floor; preserve prior trusted releases and backups. No native Windows install, actual removable-media testing, Raspberry Pi deployment, full authenticated browser tests, independent security review or GitHub CI evidence. Next: 15L plugin SDK and expansion interfaces.
