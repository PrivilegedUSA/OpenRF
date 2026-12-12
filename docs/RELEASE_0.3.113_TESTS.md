# OpenRF v0.3.113 — Phase 14N and responsive Map Layers

Base v0.3.112. Initial integration acceptance batch, not physical acceptance. See [RoamRF integration](ROAMRF_INTEGRATION.md) and [animal tracking hardware acceptance](ANIMAL_TRACKING_ACCEPTANCE.md).

## Changes

- Wider map-contained Layers sheet, capped at 900 CSS pixels and aligned to the existing map control rail. Existing height policy and smaller navigation/observation popups retained. Sticky category jump buttons and responsive checkbox grid; original controls retained. Private tracking remains opt-in. Close the sheet to pan and reopen for safe-zone capture; unsaved draft remains when only the sheet closes.
- Integration tests cover imported profile/zone through received GPS, opt-in history, battery, sampled alert, restart, metadata export and profile deletion; all animal routes reject unauthenticated and cross-site requests, and the guest portal does not expose them.

## Validation

Python 3.13.5, Node 22.16.0. Eight parallel Python groups: 1,734 tests, 1,731 passed, three skipped, zero failures/errors. Three new integration tests cover cross-domain lifecycle and private HTTP/guest boundaries. Full final JavaScript regression run: 307 suites, zero failures; initial four failures due to the additional workspace binding, event fingerprint and feature bridge fixture were corrected and rerun. The new responsive sheet regression tests compact, desktop and narrow map rectangles, independent gear sizing, category jumps and retained controls. The original map fragment retained all 607 IDs and all 393 original form/button controls (attribute inventory compared with v0.3.112). No backend runtime changes or schema migrations.

Isolated rendered Chromium fixture used the generated Layers HTML, actual app CSS and actual alignment/jump functions, with a synthetic map rectangle and no external requests. Passed at 1280×800 (900×608 sheet), 1920×1080 (900×888), 390×700 (304×508); checked map/rail containment, no horizontal overflow and Animal Tracking category jump. This was not a full OpenRF browser startup, live map, real touchscreen or map renderer test. Existing native-browser and hardware acceptance remain pending. 578 Python sources passed compilation and best-effort Python 3.11 grammar, generated HTML/runtime and version sync, API inventory and documentation link checks. Synthetic upgrade from v0.3.112 passed 14 snapshot sections, six SQLite databases per stage and two restarts. No Windows installer, installed wheel, coverage floor, CI or physical hardware validation.

## Decisions and limitations

The sheet uses available map width with a maximum of 900 CSS pixels (the existing 56-pixel right rail, map header and bottom controls stay clear); on narrow layouts the sticky category buttons scroll horizontally. Category navigation scrolls within the sheet rather than changing overlay state or introducing a new map. All existing layer and import controls remain. Close the sheet to pan the map for boundary capture; reopening preserves the editor unless another existing tracking lifecycle action clears it. Field-readable touch/contrast verification on the actual Pi remains outstanding. Phase 14 initial software sequence is closed; see [acceptance register](ANIMAL_TRACKING_ACCEPTANCE.md) for deferred capabilities and hardware gates. Phase 15 is next.

Focused checks: `PYTHONPATH=.:tests python -m unittest test_animal_integration_v3113 -q` and `node tests/test_map_layers_sheet_v3113.js`. Full local preflight: `bash tools/test-openrf-linux.sh`.
