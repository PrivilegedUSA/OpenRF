# OpenRF v0.3.184 — G2 shared hiking routes

Cumulative release from v0.3.183. Host explicitly selects a private imported trail to share a bounded snapshot with a published hike; participants can download GPX or read versioned route JSON. Existing map trail overlay is reused with a distinct snapshot label; no GPS request, routing or automatic tracking is started. See [Community](COMMUNITY.md).

## Local verification
- All 42 Community Python integration tests passed after correcting a new test's event-order assumption and rerunning the complete group.

- Two new real TLS tests exercise geometry validation, segment gaps, GPX download/parse round-trip, restart, replacement, cancellation, removal, grant isolation, and private-field omission. The existing authenticated owner HTTP test now checks selection by private trail ID, explicit consent, guest-key denial, snapshot independence after deleting the source and removal.
- 21 pairing/security/recovery and offline trail tests passed. Existing SQLite unclosed-connection warning remains.
- Nine JavaScript regression scripts passed (six Community including the new G2 flow, existing offline trail UI, new simulated shared map overlay, release identifiers). The map simulation verifies actual GeoJSON sent to the existing source, multi-segment gaps, map fit and clearing on return to Community.
- 24 synthetic Chromium layout scenarios passed (six viewports, four themes, shared-route card, Community spacing and account icon geometry). Not an authenticated browser-to-map acceptance test.
- 693 Python sources passed compilation and best-effort Python 3.11 grammar checks. Canonical version, generated HTML/runtime, API inventory, feature register and release history checked.

Changed: community event backend, guest pairing handler, owner library moderation route, Community JS/HTML, existing map bridge and offline-trail JS, tests, layout fixture, release metadata and planning documentation. Additive participant-store route table/cleanup trigger; no main database migration, key reset or new dependencies. No change to account icon sizing.

Limits: imported GPX only, one snapshot per hike, at most 5,000 positions and 100 segments, no connected gaps, no routing or verification of safety/access. Map preview requires loaded vector style; polar and antimeridian-spanning bounds not previewed. Existing online map settings may request tiles in the displayed area. No guest inline map or automatic offline basemap download; GPX file works with compatible map apps. Already downloaded copies cannot be recalled. Routes stored plaintext, excluded from existing backups/exports. Explicit check-ins, native Companion and calendar integration remain open. Full regression, actual Firefox/phone/Pi map behavior, Windows installation and GitHub CI unverified. Next: G3 participant check-ins.
