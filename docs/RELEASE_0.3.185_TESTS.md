# OpenRF v0.3.185 — G3 voluntary event attendance

Cumulative release from v0.3.184. Host opens and closes check-ins for published events; authorized guests explicitly report arrival, completion and withdrawal. Attendance and RSVP are independent, and the named roster is available to the host only. No location collection or safety monitoring. See [Community](COMMUNITY.md).

## Local verification

- 45 Community Python integration tests passed, including three new G3 real TLS tests for permissions, self-report lifecycle, restart, withdrawal, cancellation, capacity and cleanup. Existing posts, media, invitations, events and route regressions passed.
- 15 guest pairing, security and recovery tests passed, including the extended real owner HTTP test for opening/closing, confirmation and guest-key denial. An existing SQLite unclosed-connection warning remains.
- Eight Community/map JavaScript test scripts passed, including the new simulated owner roster, consent and open/close flow. Release version JavaScript and one Python release-version test passed separately.
- 24 synthetic Chromium layout scenarios passed (six viewport sizes, four themes), including attendance roster, card gaps and account icon sizing.
- 694 managed Python sources passed compilation and best-effort Python 3.11 grammar checks. Version synchronization, generated frontend and private API inventory and feature register checked.

Changed: community event backend, guest HTTPS handler, private library moderation handler, Community management JS and HTML, Python/JS tests and synthetic layout fixture, release metadata and planning docs. Additive check-in and window tables plus cleanup triggers in existing participant store. No main database migration, credential reset or extra dependencies.

Limits: 128 self-reports per event, one per identity, no verified arrival or safe-return claim. Host explicitly opens/closes; windows persist across restart but Community still requires enabling. No automatic time gates, location, reminders, queued delivery or emergency dispatch. Attendance is plaintext and excluded from existing backups and exports. Host-assigned names may be nonunique and base clock accuracy determines displayed receipt times. Calendar integration, full navigation and organizer participation remain open. Full regression, actual mobile/Pi/Firefox acceptance, Windows installation and GitHub CI remain unverified. Next H1 browser/mobile access foundation.
