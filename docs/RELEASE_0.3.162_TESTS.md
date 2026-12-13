# OpenRF v0.3.162 — Device Security D follow-up

See [security guide](DEVICE_SECURITY_PLAN.md). This is the user-requested PIN and sidebar/account usability follow-up, not batch E or a multi-user implementation.

## Validation

- Verified v0.3.161 input release (1,903 entries); existing managed source paths preserved.
- 35 focused and related Python tests, plus 515 subtests, passed. Actual loopback HTTP tests covered 4-digit PIN creation, 4–10 digit policy, password change, PIN removal, independent password fallback, five-minute PIN cooldown, credential persistence, session revocation, unauthorized/cross-origin/embedded request rejection, lock/session regressions and resource registration. Disposable credentials and database only.
- JavaScript regression run: 342 files passed, one outdated sidebar position expectation failed; updated it to require App Settings as the last footer control and the account menu after messaging. The affected test passed on rerun. No production change after the initial run.
- Nine isolated Chromium sign-in/lock layout cases passed at touchscreen, desktop and phone sizes, including keypad entry, backspace, clear and password fallback. Twelve isolated account-header viewport/theme cases and three account-settings layout cases passed. The latter used actual server-returned HTML with isolated Chromium rendering, not authenticated navigation.
- API inventory and synthetic upgrade checks passed; preserved 14 snapshot sections and six SQLite databases at each stage, with two verified restarts. No database migration or mandatory dependency introduced.

## Limitations

PIN lockout is in-memory; restart and offline verifier guessing remain limitations, particularly with short PINs. Strong passwords are preferable. Open mode still has no authentication requirement; switching modes and first-run provisioning still require terminal configuration. Browser locking is not system-wide device security. Full Python regression, full authenticated Chromium acceptance, Windows/WSL installation, physical touchscreen, GitHub CI and independent security review not performed. No multi-user authorization or role isolation added. Next: Device Security E — user accounts and permissions.
