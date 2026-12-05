# v0.2.337 — Phase 0G native reader process hardening

Baseline v0.2.336. Revisit only the deferred native-reader security boundary.

## Changes

- `openrf/survival_kiwix.py`: allowlisted child environment; isolated exec-in-place Linux no-new-privileges launcher; restrictive umask and neutral cwd; preserve existing FD closure, PID/socket checks and native-disable policy. Fail closed on launcher failure. No new runtime packages or route/schema changes.
- `openrf/static/survival-library.js`: visible warning when native loopback access is unauthenticated. No changes to frame permissions or guest sharing permissions.
- `tests/test_survival_kiwix_v265.py`: three additional regressions for environment policy, actual test-double process privilege state and failed launcher cleanup. `tests/test_survival_reader_frontend_v268.js`: warning assertion.
- Update security, library, roadmap and release documentation; synchronize version identifiers.

## Local validation

Python 3.13.5 Linux: 142 Survival Library tests (including 15 managed reader tests), 12 release tests and 10 local authentication tests passed; 231 JS regression files passed; 384 Python sources compiled and passed Python 3.11 grammar checks. Generated HTML, version synchronization, route inventory and HTTP security/offline map preflight passed. The actual child fixture verified `/proc` NoNewPrivs, PID ownership, umask, cwd and absence of synthetic secrets. It is a Python HTTP test double, not Kiwix or real ZIM content. No native Kiwix executable was present. Full Python regression, coverage, rendered browser, Ruff/mypy and target platform validation not performed for this patch.

## Target validation

Use the normal updater. In WSL or Raspberry Pi OS run as a non-root user. Open a trusted, non-sensitive indexed ZIM; verify the reader, search, stop, guest sharing and local AI archive retrieval if configured. Check that the UI warns that the native reader is not password-protected. Stop the app and launch with `OPENRF_DISABLE_NATIVE_KIWIX=1 python3 -m openrf`; verify managed native browsing is disabled and non-ZIM documents and explicitly shared original files still work. Restart normally to restore native reading. Custom installations requiring loader environment variables may fail until properly installed. Do not expose the native or admin ports to LAN. See [security](PHASE_0G_SECURITY.md) for limitations.

Native authentication, filesystem/network isolation, real native compatibility and existing Kiwix troubleshooting remain open; this is not 0G completion. 0H SQLite warnings and shutdown work are not addressed here. Preserve the original expansion roadmap and archived Android source.
