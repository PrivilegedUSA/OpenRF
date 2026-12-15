# OpenRF v0.3.183 — Group events foundation and account icon

Cumulative G1 release from v0.3.182. Account silhouette changed from 24×24 to 20×20 CSS pixels; 44×44 touch target retained. Community owner Feed shows event summaries; Manage allows publishing, cancelling and deleting local gatherings/hikes. Paired guest browser and versioned API support changing/withdrawing self-reported RSVPs. Meeting time is explicit offset ISO format, normalized to UTC. No GPS tracking or verification.

## Local validation

- 40 Community Python integration tests passed (`PYTHONPATH=.:tests python -m unittest discover -s tests -p 'test_community*.py' -v`), including three new G1 tests. Real HTTPS lifecycle, access, persistence, validation, aggregate privacy and forgotten-identity cleanup.
- 15 pairing/security/recovery tests passed (`PYTHONPATH=.:tests python -m unittest test_guest_pairing_v167 test_guest_security_v168 test_guest_recovery_v169 -q`), including new owner HTTP create/cancel/remove, confirmation and unauthorized guest-key denial checks. Existing SQLite unclosed-connection resource warning observed.
- Five Community JS tests, five header JS tests and release asset version JS test passed. New owner event test covers confirmation, safe rendering and cancellation/removal.
- 24 Chromium synthetic layout scenarios passed (`python tools/check_community_layout.py --chromium /usr/bin/chromium`), six viewports and four themes, including actual-sized account SVG fixture and 44-pixel target, event cards, spacing and center alignment. Not a complete authenticated browser/device test.
- 692 Python sources compiled and passed best-effort Python 3.11 grammar checks; generated HTML, canonical version, API inventory and feature register checks passed. Release history and complete archive checked during packaging.

Changed: `openrf/community_events.py`, `guest_pairing.py`, `routes/library.py`, `static/community-management.js`, `static/app.css`, Community HTML fragment/generated index, event tests, existing owner HTTP and layout tests, documentation, planning register and version metadata. Existing participant storage gets additive tables and cleanup triggers, not a main database migration. Existing credentials remain valid.

Limits: host-created events only, 32 events, 128 RSVPs per event; plaintext storage excluded from current feed export/retention and content backups. Aggregate RSVP counts are historical and may include revoked participants until forgotten. No guest-created events, individual attendee roster, shared routes, check-ins, reminders, calendar sync or native Companion yet. Full regression, Windows installation, GitHub CI, actual Firefox/phone/Pi acceptance remain unverified. Next G2: shared hiking routes.
