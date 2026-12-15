# OpenRF v0.3.164 — Device Security F

Initial device integration; see [security guide](DEVICE_SECURITY_PLAN.md) and [Feature Completion plan](FEATURE_COMPLETION_PLAN.md).

## Test scope

- Actual loopback HTTP tests: device settings, password confirmation, mode changes, session revocation, cross-origin denial, restart persistence, HTML-escaped device name, restricted role boundaries and existing PIN/password behavior.
- Private runtime files: checked owner-only record permissions and supported backup exclusions. Node-based UI tests cover browser-only dim/wake timer and Open-mode session redirect. No native display power claims.
- Run the focused tests with `PYTHONPATH=.:tests python -m unittest test_device_security_v164 test_browser_users_v163 test_owner_lock_v161 test_account_v162` and `node tests/test_device_security_v164.js` from the source directory. Use only disposable test data.

## Recorded local results

- 63 related Python tests passed in the combined security/static/backup run. One added backup exclusion test subsequently passed alongside the three new device-security tests (64 distinct related tests). All 15 release tests passed.
- All 344 JavaScript regression files passed, including the new dim/wake and session-redirect test. No real authenticated browser or physical touchscreen was used.
- 659 Python sources passed compile/grammar checks; API inventory, version synchronization and 1,854 documentation links passed.
- Three actual CLI starts with isolated HOME/database preserved name, dim setting and PIN, switched Open/Personal modes across restarts and cleaned up developer token files on shutdown. Fresh non-interactive launches used pre-provisioned credentials; this was not graphical first-run acceptance.
- Synthetic upgrade from the actual extracted v0.3.163 source preserved 14 snapshot sections and six SQLite databases across two verified restarts. Windows updater not executed.

## Manual acceptance

1. Launch from the project directory as the local OS owner. Open My Account → Security & users. Change device name, idle minutes and dim minutes using current owner password. Sign in again after saving idle timeout; lock manually and verify clock/name/keypad. Wait for optional visual dim and tap to restore.
2. Enable Open mode with explicit OPEN confirmation and current owner password; then restore Personal. Verify previous cookies no longer authorize private APIs, startup requires sign-in in Personal/Shared, and Open bypass applies only locally.
3. Test restricted account pages and denial of owner routes. Verify guest listener remains isolated. Stop server and rehearse recovery only on a disposable install. Backup data separately, not runtime verifiers.

## Limitations

Graphical first-run/recovery, native kiosk/display power, per-module grants, persistent throttling, at-rest security decisions, full browser/Windows/Pi acceptance and independent security review remain outstanding. The lock-page dim only changes visual brightness. Full Python suite and actual GitHub CI are not asserted. No new dependency or database migration.
