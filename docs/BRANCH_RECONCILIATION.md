# OpenRF v0.2.290 — branch reconciliation

## Sources

- Common ancestor: OpenRF-v0.2.268.zip.
- Architecture branch: OpenRF-v0.2.280.zip from December 4, 2026 (Field Toolkit and Phase 0A–0E partial).
- Survival Library branch: uploaded OpenRF-v0.2.289.zip (later Kiwix mirror/archive validation, offline AI, sharing and education work).
- New unique cumulative version: 0.2.290. Historical overlapping release numbers refer to different branches; original release notes are retained.

## Merge decisions

- Retain the architecture branch's server/router and workspace boundaries, moving all 53 Survival Library method/path registrations from the newer branch into `openrf/routes/library.py`, including early POST handling and the six new body ceilings. Preserve library service initialization and cleanup, same-origin checks, binary/media behavior and static asset delivery.
- Retain the newer library backend implementations and bundled content; merge its page markup, CSS and scripts with the Field Toolkit and native module graph. Regenerate HTML fragments; use the shared frontend request transport for new library scripts. Preserve first-party asset allowlists and automatic JS syntax discovery.
- Retain files from both branch inventories, the bundled offline map, and both release histories. Update release/version markers and tests affected by source locations, cache tags, route counts and the shared test transport.
- Do not change personal data, install/update local files, or expose the administrative API. Keep Phase 0E active rather than starting 0F. No live archive download, native Kiwix/Kolibri/Ollama, physical hardware, browser startup or Windows updater execution was validated by this merge.

## Validation

See the release-specific validation notes for measured test results and limitations. This is a reconciled development bundle, not a physically verified installation.
