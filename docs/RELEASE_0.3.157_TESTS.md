# OpenRF v0.3.157 — Phase 19C

Initial [camp games](CAMP_GAMES.md). All three initial Phase 19 batches delivered; next [Device Security & User Management](DEVICE_SECURITY_PLAN.md). Existing Feature Completion & Integration and acceptance gates remain active.

## Validation

- Input v0.3.156 archive verified: 1,884 entries.
- Focused game tests passed: initial chess legal move counts (20 and 400), special moves, king safety, mate/stalemate, tic-tac-toe, invitation/ack, duplicate and missing moves, and save replay.
- 646 Python sources compile and pass best-effort Python 3.11 grammar checks; API inventory, generated HTML and version checks passed.

- All 342 JavaScript regression files passed.
- 12 focused Python tests passed (frontend asset/bootstrap/HTML checks, release history and static resource tests).
- 16 isolated Chromium viewport/theme combinations passed: 1280×800 touch and mouse, 1920×1080 mouse, 390×700 touch, across four themes. Exercised board move, invitation, duplicate reception and file export/import. Synthetic manual peer messages only.
- Synthetic upgrade from v0.3.156 preserved 14 data snapshot sections and six SQLite databases across two restarts.
- Release history: 1,813 local links passed.

## Limits

No new mandatory dependencies, API endpoints, database migrations or background services. Manual direct-message exchange only, explicit local saves, limited chess draw adjudication. No physical mesh transmission, full Python regression, Windows install or GitHub CI claims.
