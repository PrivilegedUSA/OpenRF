# OpenRF v0.3.102 — Phase 14C

Base v0.3.101. See [native tracking plan](ROAMRF_INTEGRATION.md). Adds received position adapter and bounded local last-known fix, not map rendering or history.

## Local validation

- Python 3.13.5 and Node 22.16.0. Complete Python inventory in eight parallel groups: 1,683 tests, 1,680 passed, 3 skipped, zero failures/errors. Following SDK source verification, allowed missing `fromId` when numeric sender matches enrollment; reran 18 focused animal and mesh tests successfully, including the added assertion for unknown cached sender ID. Not a second full run.
- All 295 JavaScript regression suites passed; the mocked management page test also passed after final explanatory text update.
- 560 Python sources compiled and passed best-effort Python 3.11 grammar checks; route inventory, synchronized versions, generated frontend/runtime, shell/JS syntax and 1,335 documentation links passed.
- Synthetic upgrade v0.3.101 to v0.3.102: 14 snapshot sections, six SQLite databases per stage, two verified restarts; profile/position persistence, conflict and assignment retirement covered separately by focused tests.
- Standard deterministic complete archive builder and original managed path preservation checks.

Changed functional files: `openrf/animal_tracking/positions.py`, `profiles.py` in the same directory, `openrf/mesh.py`, `openrf/server.py`, `openrf/routes/animals.py`, `openrf/static/animal-tracking.js`, `tools/frontend_html/page-animal-tracking.html` and generated `index.html`. Added `tests/test_animal_positions_v3102.py`, updated roadmap, README, release history and synchronized version markers.

## Decisions and limits

Uses the existing optional Meshtastic SDK serial bridge, position pubsub topic and SDK receiver node number, not a second connection. Confirmed schema against [Meshtastic Python SDK](https://python.meshtastic.org/mesh_interface.html) and [position protobuf](https://github.com/meshtastic/protobufs/blob/master/meshtastic/mesh.proto). Explicit receiver scope `meshtastic-xxxxxxxx` (eight hex digits) and enrolled collar ID required; legacy custom labels must be edited, never automatically associated. GPS solution `timestamp` required (optional 0–999 millisecond adjustment); collars must include the positional timestamp flag. clock-sync `time`, receive time and SDK cache not substitutes. Manual positions, malformed or future fixes, explicitly MQTT-marked packets, self-reports and pre-assignment fixes rejected. Coordinates and identity unverified, accuracy and direct contact unknown. No history: one persistent latest row per active assignment, purged on reassignment/unassignment/deletion. Same-time coordinate conflicts withheld until a newer valid fix; duplicate and older packets do not renew receipt. Refresh shows snapshot age; no continuous UI updates. No map, telemetry ingestion, alerting, encryption or radio configuration in this batch. No real SDK/firmware hardware, GitHub CI, Windows installation, rendered-browser, installed-wheel or coverage validation claimed.
