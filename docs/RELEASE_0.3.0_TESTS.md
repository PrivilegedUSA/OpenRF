# OpenRF v0.3.0 — Foundation development milestone

Built from v0.2.350. The operator confirmed that release installed cleanly and passed GitHub CI, elected to defer another independent review and requested the milestone release. All planned Phase 0 and Phase 0P implementation batches are closed for development sequencing. This is not a security certification, public installer release or proof of hardware readiness.

## Scope

- Synchronize backend, frontend cache/version markers, Electron metadata and bundle manifest to 0.3.0.
- Update current project/contributor status, roadmap and acceptance record; retain historical records and the original expansion roadmap.
- No changes to functionality, API, schema, security policies, dependencies or archived Android source. Phase 1B is the next feature batch.

## Validation

See [v0.2.350 evidence](RELEASE_0.2.350_TESTS.md) for the previous baseline's full regression and eight coverage gates. The operator reported installation and GitHub CI success for that version; independent CI logs and detailed feature/data smoke tests were not supplied. Current release validation is recorded below separately.

Native Kiwix isolation/authentication and real reader compatibility, Windows updater rollback, actual native installers, real hotspot, ARM64/Pi and physical device/power, large-data workloads and redistribution clearance remain outstanding. Additional independent review is deferred, not passed. No unsafe native-reader fallback for untrusted archives. See [acceptance decision](PHASE_0P_ACCEPTANCE.md).

| Current release check | Result |
|---|---|
| Canonical version synchronization, generated shell and API inventory | Pass |
| Python source compilation and best-effort Python 3.11 grammar | 400 files passed |
| Release/version/history regression tests | 15 passed |
| JavaScript regression suites | 232 passed after updating three legacy v0.2-only asset-version assertions to the canonical version helper; no functional assertions weakened |
| Local documentation links | 810 checked; 269 validation records and 304 archived changelog entries |
| HTTP-only security/offline-map preflight | 12 checks passed; rendered browser not run |
| Installed wheel | 284 files verified; default/reduced CLI profiles, credential rotation and startup/shutdown checks passed |
| Synthetic populated-data upgrade | v0.2.350 to v0.3.0; 14 snapshot sections, six databases per stage, two restarts passed |
| Archive staging and integrity | Deterministic complete release builder/verification passed |
| Source comparison | All previous managed files retained; runtime file changes are solely the version markers. Expansion roadmap and Android archive unchanged. |

The full Python regression and coverage suite was not repeated for this version-only runtime change. Pinned Ruff/mypy, rendered browser and real native/device tests were not rerun locally. v0.3.0 installation and GitHub CI are pending and must not be inferred from the confirmed v0.2.350 baseline.
