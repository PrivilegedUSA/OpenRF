# OpenRF v0.3.182 — Community and header usability

Cumulative owner-feedback patch from v0.3.181; planned G1 group events is not included. See [Community](COMMUNITY.md).

- 41 targeted Python tests passed across final authentication, bootstrap, shared users, local guards, frontend/static/release checks, Community management, browser policy and owner lock (31 + 4 + 3 + 3). Expired well-formed login POST redirects without a cookie; malformed setup replay and unsafe origins still rejected. External Personal/Shared top-level document GETs allowed only with explicit browser navigation metadata; API, embedding, Open mode and cross-origin POST protections retained.
- Nine Node scripts passed: Community management, photo and poll review, guest Community controls, header, clock, battery, Wi-Fi and version checks.
- `python tools/check_community_layout.py --chromium /usr/bin/chromium`: 24 isolated browser scenarios (six viewports, four themes), main-area center, spacing, view switching, literal text handling and overflow. Mocked data and account footprint, not physical device or full logged-in browser acceptance. Separate platform matrix obtained eight passing scenarios before interruption; full result unavailable.
- Source compilation/grammar check, generated HTML, API inventory, release identifiers, feature completion register, release history and ZIP validation.

Changed: Community and shell HTML fragments/generated index, `community-management.js`, `app.css`, `server.py`, `browser_sessions.py`, affected frontend/login tests, new `tools/check_community_layout.py`, Linux CI, documentation and synchronized version metadata.

No schema changes, credential reset, or re-pairing. Main owner feed is read-only, with on-demand approved photo previews; guest browser supports participation. Manage holds existing controls. Owner posting, richer profiles, direct messaging and media browsing remain pending. Map overlay remains right-aligned to avoid changing map controls; other headers center the clock and battery group and wrap actions to a separate row when necessary. Full regression, actual Firefox/phone/Pi operation, Windows install and GitHub CI unverified. Next planned G1: group events.
