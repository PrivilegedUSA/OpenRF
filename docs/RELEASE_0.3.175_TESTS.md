# OpenRF v0.3.175 — Feature Completion E2

Cumulative from supplied v0.3.174. [Community guide](COMMUNITY.md).

- 33 targeted Python tests passed (7 new E2 tests and 26 prior/extended E1, pairing, security, recovery and legacy guest board/moderation tests). Real loopback HTTPS covers comment grants/authorship, author edits, host deletion via actual private HTTP, reaction uniqueness and replacement, bounds, revoked credentials, restart persistence, cascade, escaped browser markup, duplicate form fields and additive E1 schema migration. Initial regression caught an unintended parser change; fixed before successful rerun. Existing SQLite ResourceWarnings were observed.
- Three Node fixture checks and one JavaScript syntax check passed. These are not real browser engine tests.
- Repeat: `PYTHONPATH=tests:. python -m unittest test_community_v175 test_community_v174 test_guest_pairing_v167 test_guest_security_v168 test_guest_recovery_v169 test_survival_guest_board_v340 test_survival_guest_moderation_v341 -q`; `node tests/test_community_frontend_v174.js`; `node tests/test_guest_security_frontend_v168.js`; `node tests/test_guest_recovery_frontend_v169.js`; `node --check openrf/static/survival-library.js`.
- Existing Linux CI discovers Python and JS tests automatically.

Changed: `openrf/community.py`, `openrf/guest_pairing.py`, `openrf/routes/library.py`, `openrf/static/survival-library.js`, `tools/frontend_html/page-emergency.html`, generated HTML and release identifiers, new E2 Python test and extended E1 owner Python/JS tests, Community guide, roadmap/register/generated audit, changelog, README and release history.

Additive migration of private participant database; no main DB migration or re-pairing. No downgrade recommendation; E1 deletion does not clean up E2 child records. Comments limited to 16 per post, 500 characters each; one reaction per participant per post and 64 identities per post. No edit history, reaction identity list, private messages, attachments or dedicated content export/recovery. Plaintext on base, existing content backups exclude this store. Full suite, real browser/phone/Pi/Windows installation, independent security review and GitHub CI not run. Next E3 direct messaging and moderation.
