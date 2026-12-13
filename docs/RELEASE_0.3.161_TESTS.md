# OpenRF v0.3.161 — Device Security D (initial)

See [security guide](DEVICE_SECURITY_PLAN.md). Manual browser-session locking, configurable idle timeout and local clock/Medical ID link. No change to Open mode or guest service access. Validation results below.

## Validation

- Input v0.3.160 ZIP verified: 1,898 entries, SHA-256 `f0d7ca924befdd9f9fe19efb7f91c8fbf66a4e32aef9cdb87f54c66372ead3e1`.
- 62 focused/related Python tests passed across browser credentials and sessions, new lock tests, local authentication, Medical ID, static resources, release history, HTML generation and router tests. Manual locking rejects the old session; activity cannot revive expired sessions; normal API reads do not refresh the idle deadline; absolute expiry remains in force. Tested real HTTP requests, CSRF/origin checks, Medical ID opt-in and continued developer/health access. Initial static-resource test was updated to verify the explicitly registered server-loaded lock script; affected tests passed on rerun.
- 343 JavaScript regression files passed, including new simulated clock, trusted activity, inactivity redirect and history restoration checks. Initial direct-fetch assertion was corrected by using the existing shared request helper; complete JavaScript rerun passed.
- Nine isolated Chromium layout cases passed (password, PIN and locked page at 1280×800 touch, 1920×1080 desktop, and 390×700 touch). Actual shipped clock code, visible credential field, touch target size, overflow and opt-in Medical ID link checked. These are not authenticated browser navigation tests.
- Four disposable interactive Linux CLI launches passed: configure five-minute timeout, restart with persisted timeout, select Open mode, and restart into Open mode without credential prompt. Private test credentials and database discarded.
- 654 Python sources passed compilation/grammar checks, generated HTML and version synchronization checked; API inventory and documentation links checked.
- Synthetic upgrade from exact v0.3.160 source preserved 14 snapshot sections and six SQLite databases across two restarts. No database migration or mandatory dependency added.

## Limits

The lock is a browser-session boundary, not a system-wide kiosk lock. Different browser sessions and developer tools are not revoked, and already authorized work may continue. Background server workers are not intentionally stopped; browser-only activities may stop. Client polling and concealment are best-effort and do not promise immediate erasure in suspended or previously opened tabs. Personal mode starts signed out after server restart; Open mode remains intentionally unprotected for local owner use. Physical display dimming/sleep, kiosk control, full authenticated Chromium workflow, full Python regression, Windows/WSL install, GitHub CI and independent security review not performed. Existing Community and companion-access plans remain unchanged. Next: Device Security E — user accounts and permissions.
