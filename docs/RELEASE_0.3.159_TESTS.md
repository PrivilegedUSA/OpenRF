# OpenRF v0.3.159 — Device Security B (initial)

Native owner sign-in, session expiry/revocation and sign-out. Existing password verifier retained; first-run provisioning still uses the local terminal. See [Device Security](DEVICE_SECURITY_PLAN.md). The new [Camp community plan](FEATURE_COMPLETION_PLAN.md) is documented, not implemented.

## Validation

- Verified input v0.3.158 complete bundle (1,892 entries).
- Four new browser session tests and 34 related Python tests passed (38 total; including historical password, local auth, Medical ID, static resources, generated HTML, release versions and release history). Tests exercised cookie rotation, expiry, capacity, duplicate rejection, login CSRF, revocation, developer-token independence, cross-origin write rejection and restart invalidation. Historical HTTP Basic owner-password expectation updated intentionally; reusable owner passwords now authenticate only via native login.
- All 342 JavaScript test files passed. 650 Python sources compiled and passed grammar checks; generated frontend, version synchronization and API route inventory passed.
- Actual Linux CLI with disposable pre-provisioned owner verifier: two launches, native login and authenticated API, unchanged credential file, old session rejected on restart, developer token cleaned up. No token retrieval needed.
- Chromium loopback navigation blocked by environment policy (ERR_BLOCKED_BY_ADMINISTRATOR); nine isolated sign-in/error/sign-out layout cases at 1280x800, 390x700 and 1920x1080 passed. No full browser login acceptance claim.
- Synthetic upgrade from v0.3.158 preserved 14 snapshot sections and six SQLite databases across two restarts.
- Full Python regression, Windows/WSL installation, CI, independent security review and physical Pi remain unverified. First-time setup still requires interactive terminal provisioning.

## Limits

Loopback HTTP only. Sessions are in-memory and expire after 12 hours or restart. Sign-out revokes the browser cookie but does not clear already-rendered information in other tabs, stop background services or implement a lock screen. The browser cookie is HttpOnly and SameSite=Strict; cookies are not isolated by port. Local processes remain trusted; no LAN or proxy exposure. GUI provisioning, device name, PINs, automatic locking and multi-user separation remain outstanding. No mandatory dependencies or data schema changes.
