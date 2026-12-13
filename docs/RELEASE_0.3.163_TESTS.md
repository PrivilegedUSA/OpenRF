# OpenRF v0.3.163 — Device Security E

See [security guide](DEVICE_SECURITY_PLAN.md). Initial Shared mode and restricted account boundary; not full multi-user module sharing.

## Validation

- Focused real loopback HTTP tests covered Shared mode, account creation, owner and restricted session access, restricted writes, cross-origin denial, standard password change, role revocation, deletion and Personal mode return. Store tests covered private permissions, persistence and invalid roles/usernames.
- Sidebar regression checks require Settings outside the scrollable workspace list, before all three status lines.

- 47 distinct focused/related Python tests passed across browser, account, lock, local-auth, static-resource and release suites. The final shared-account tests also exercised the existing four-digit owner PIN and refusal to treat it as a restricted-user credential.
- All 343 JavaScript regression files passed after the final sidebar CSS change. 15 isolated account layout checks passed; the eight desktop/touchscreen theme cases checked the fixed Settings position while scrolling and status ordering. No live authenticated Chromium navigation was performed.
- 658 Python sources passed compile/grammar checks, API inventory and release version checks passed, and 1,848 documentation links were checked.
- Synthetic upgrade from the actual extracted v0.3.162 source preserved 14 snapshot sections and six SQLite databases at each stage, with two verified restarts. No database migrations or mandatory dependencies added.

## Limitations

Existing module data remains owner-only. No additional administrator, per-module grant, Community account integration, physical kiosk validation or independent security review. In-memory rate limiting resets on restart. Full Python regression, Windows installation and GitHub CI are not verified.
