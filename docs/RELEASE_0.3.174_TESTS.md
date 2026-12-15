# OpenRF v0.3.174 — Feature Completion E1

Cumulative from supplied v0.3.173. See [Community guide](COMMUNITY.md).

- 26 targeted Python tests passed: 5 new real loopback HTTPS Community scenarios and 21 existing/extended pairing, security, recovery and legacy board/moderation tests. The existing private owner HTTP integration test now checks confirmed owner-only Community enable/grant. Covers default deny, restart persistence, server-set authorship, author-only removal, host moderation, quotas, paging, recovery and revocation, escaping and CSRF. Initial test fixture naming collision fixed before successful run. SQLite ResourceWarnings appeared in the regression run; no failures.
- Three Node fixture checks passed: E1 host controls and existing C2/C3 controls. JavaScript syntax check passed. These are not browser engine tests.

Changed: `openrf/community.py`, `openrf/guest_pairing.py`, `openrf/routes/library.py`, `openrf/static/survival-library.js`, `tools/frontend_html/page-emergency.html`, generated HTML and release identifiers, new E1 Python/JS tests, extended C1 owner test, roadmap/register/generated audit, changelog, README, guest and Community guides and release history.

No main DB migration or re-pairing required; additive private participant DB tables. Community is disabled each session by default. Existing posts are visible to all granted participants; no private messaging, comments, reactions or media. Feed is excluded from content backup and is not encrypted at rest; dedicated content recovery/export remains open. Full suite, independent security review, actual browser/phone/Pi/Windows installation and GitHub CI not run. Next E2 comments/reactions.
