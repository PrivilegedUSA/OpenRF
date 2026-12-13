# OpenRF v0.3.158 — Device Security A

Reusable browser password and architecture. See [Device Security plan](DEVICE_SECURITY_PLAN.md). Normal interactive Linux/WSL testing no longer requires copying a per-launch token after provisioning. The existing developer credential is retained.

## Validation

- Input v0.3.157 archive verified: 1,889 entries.
- Five focused browser-password tests passed on final code: owner-only file, salted verifier, reset, malformed/insecure credential rejection, bounded guesses, successful-verification cache, and HTTP auth across two server restarts. Existing 13 local-auth tests passed, including route gating, cross-origin rejection, guest separation and token cleanup.
- Actual Linux pseudo-terminal rehearsal passed against a disposable HOME/database: hidden first-run password and confirmation, private API auth, restart without another prompt, explicit owner password reset and orderly token cleanup. No live user data or real credentials were used.
- All 342 JavaScript regression files passed; 15 release-related Python tests passed.
- 648 Python sources compile and pass best-effort Python 3.11 grammar checks; API inventory and generated release version checks passed.
- Synthetic upgrade from v0.3.157 preserved 14 data sections and six SQLite databases across two restarts.

## Limits

No new mandatory dependencies, API endpoints, database migrations or background services. HTTP Basic remains transitional, and the developer token still authorizes tooling via Basic/Bearer. The password is scoped to the Linux user and listening port, not to individual OpenRF users. Non-interactive starts without a configured password retain the existing tooling token path. Actual WSL/Windows launcher TTY behavior, full Python regression, browser credential caching, GitHub CI, independent security review and Pi operation remain unverified. Session login, PINs, user data boundaries, lock screen, automatic locking and open/shared device modes remain planned. Do not expose the loopback service via LAN or proxy.
