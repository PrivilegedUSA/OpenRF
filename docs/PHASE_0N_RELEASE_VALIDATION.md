# Phase 0N — Full release validation

Use cumulative releases and keep each validation batch distinct. Do not infer fresh CI success from the operator-confirmed v0.2.330 run. The planned software validation is not certification of native tools, hardware, security isolation, or public redistribution rights.

| Batch | Scope | Evidence / remaining gate |
|---|---|---|
| 1 — v0.2.339 | Feature regression, older database migrations, populated-data upgrade/restart, settings and record preservation | [v0.2.339 validation](RELEASE_0.2.339_TESTS.md); fresh CI required |
| 2 — v0.2.340 | Clean installed-wheel CLI startup, reduced services, offline assets, startup rejection/retry, backup and recovery fault handling | [v0.2.340 validation](RELEASE_0.2.340_TESTS.md); fresh CI, Windows/native tests and optional integration combinations remain |
| 3 — v0.2.341 | Final HTTP boundary and request-log privacy tests, completion assessment and residual risk register | [v0.2.341 validation](RELEASE_0.2.341_TESTS.md); [milestone acceptance](PHASE_0_COMPLETION.md) requires fresh CI and operator/target gates |

## Repeatable populated-data compatibility check

From the extracted/current managed source directory on Linux/WSL:

```bash
python3 tools/check_upgrade_compatibility.py
```

This creates a synthetic populated installation, shuts it down, starts the current source twice in separate processes against the same data, and compares 14 snapshot sections. The API version and credential rejection must be correct at every stage. SQLite integrity and foreign-key checks run after each shutdown on the six SQLite fixture files. A previously active investigation must be marked interrupted, not resumed, and its end time is not fabricated. All other compared values must match exactly.

For an actual prior-version comparison, first extract a trusted earlier cumulative bundle into a separate disposable source directory. Pass its `project/` directory (the directory containing `openrf/`, not the archive or a data directory):

```bash
python3 tools/check_upgrade_compatibility.py --previous-source /path/to/extracted-old-bundle/project
```

This executes trusted prior Python source, not arbitrary untrusted ZIP contents. The current tool creates its own temporary HOME and database, uses a restricted environment and a Python audit guard against non-fixture network connections and native command launches. This is not an operating-system sandbox. It does not access the real installation, perform radio operations, download map data, start Kiwix, invoke the production launcher, copy managed files, run the Windows updater or start a browser. The snapshots cover selected populated records/settings, not every store or all combinations of optional dependencies. The default CI invocation tests current-source restarts; it does not retrieve an earlier release from the network.

The actual v0.2.320 and v0.2.338 source trees were tested locally against v0.2.339. A separate deterministic historical-shape SQL fixture tests additive migration of older session, observation and capture tables, preserving IDs, links, data and historical/unknown provenance across repeated initialization. This fixture is not a claim to have tested every historical release.

## Repeatable installed-wheel and recovery check

```bash
python3 tools/check_python_package.py
python3 -m unittest discover -s tests -p test_install_recovery_v340.py -v
```

The package check builds and installs a wheel without package downloads (requires a compatible pip/setuptools already installed), checks the managed package payload and then exercises the real Python module entry point in separate disposable homes with `-S` (site-packages disabled). It checks default and reduced-service profiles, authenticated shell/API and bundled offline vector style/tile/glyph retrieval, optional encryption absence, credential permissions and rotation, failed launches due to an occupied port or database lock, refusal of a nonprivate runtime directory, successful retry after repairing the fixture directory, SIGTERM shutdown and SQLite integrity. The new CLI worker guards Python socket use and native command execution; this is not an OS-level sandbox. Native Kiwix and Valhalla autostart are deliberately disabled; these checks do not start a physical receiver. The existing wheel check in CI now invokes the CLI checks as part of the same wheel build.

Recovery tests check all three SQLite sidecar refusal paths and a failed atomic replacement with a consistent owner-only safety copy. When the optional encryption dependency is available, a committed WAL-backed record is encrypted and verified, recovery is refused while the WAL is outstanding, and a later stopped-app restore preserves newer live records in the safety copy. When the dependency is absent, this real encryption case skips; the two deterministic fault-path tests still run. These are primary-database checks, not a full backup/restore of every external dataset.

## Outstanding checks before milestone assessment

- Fresh CI (Python 3.11/3.14, coverage thresholds, Ruff/mypy, Chromium, package checks); check the actual result for the release being assessed.
- Real updater compatibility and rollback on a disposable Windows installation with reserved and unmanaged paths; source-level verification is not proof of installer behavior. Browser storage across an actual installed upgrade and native Electron lifecycle need their own checks.
- Native Kiwix authentication/isolation and troubleshooting remain open; disabled in this synthetic check. See [0G](PHASE_0G_SECURITY.md). Cooperative network shutdown limits remain in [0H](PHASE_0H_RESOURCE_AUDIT.md).
- Native Debian builds and install/launch checks for each supported architecture; Raspberry Pi OS/ARM64, physical modules, touchscreen and battery testing remain separate. Redistribution requirements are not cleared by successful package tests.
- Representative large data, longer-duration resource tests, and field performance remain open. Review [performance methodology](PHASE_0M_PERFORMANCE.md) and [dependency inventory](DEPENDENCIES.md).

Keep the [original expansion roadmap](EXPANSION_ROADMAP.md) unchanged and resume Phase 1B only after assessing the applicable Phase 0 software gates and documenting residual limits.
