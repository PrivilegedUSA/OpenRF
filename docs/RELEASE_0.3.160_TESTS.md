# OpenRF v0.3.160 — Device Security C (initial)

Optional owner PIN and persisted Open/Personal browser modes. See [security guide](DEVICE_SECURITY_PLAN.md). Community and optional mobile companion access are [planned](FEATURE_COMPLETION_PLAN.md), not implemented.

## Validation

- Input v0.3.159 verified: 1,895 entries; SHA-256 61208ce4bf0d2e422283df9f7f5bfa556903b543cc1244634302713fc685d874.
- 18 browser-related Python tests (including three new policy tests), 13 local-auth tests and 16 other related tests passed: 47 total. Tested private mode records, malformed/symlink rejection, PIN validation and hashing, throttling, HTTP session authorization and cross-origin rejection.
- Actual disposable Linux CLI rehearsal: six launches; interactive PIN/password setup, password and PIN reuse, explicit Open mode and persisted credential-free sign-in, return to Personal mode, OS-owner reset invalidating old PIN/password. Private API without session/token still rejected. No real user data used.
- All 342 JavaScript regression files passed; 652 Python sources passed compilation/grammar checks; API route inventory and release history checks passed.
- Synthetic v0.3.159 upgrade preserved 14 snapshot sections and six databases across two restarts.
- Release ZIP validation, deterministic build and prior source-entry preservation checked during packaging.

## Limits

CLI configuration only; no in-app credential editor, lock screen, graphical first-run wizard or user roles yet. PIN is optional and lower entropy than a password; rate limiting is in-memory and independent per verifier. Open mode deliberately grants local OS/browser users owner access; not a guest mode. No changes to private listener binding or separate guest services. No new mandatory dependencies or database migrations. Full Python regression, actual Chromium login, Windows/WSL installation, GitHub CI and independent security review not performed. No mobile companion or new guest services implemented.
