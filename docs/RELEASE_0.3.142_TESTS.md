# OpenRF v0.3.142 — Phase 17B

Initial authorized fixed-beacon bearing exercise. See [guide](RF_BEARING.md). No new API, dependency, database migration or receiver operation. Next 17C Bluetooth unwanted-tracker detection.

## Local validation

- Previous v0.3.141 release archive verified with the existing release validator (1,802 entries).
- All 327 JavaScript regression files passed, including the new geometry and wiring suite. Tests cover signed heading offsets, invalid and mismatched observations, coincident observer locations, authorization, bounded plots, conditional overlap, no overlap and window-limited overlap. The new frontend was subsequently exercised with browser fixtures.
- Ten focused Python tests passed (plus 27 subtests): frontend HTML, version synchronization, release history and static-resource checks. 621 Python sources compiled with best-effort Python 3.11 grammar checks. Generated HTML and navigation runtime, canonical release identifiers, API inventory, and 1,670 local documentation links checked.
- All 16 isolated Chromium viewport/theme combinations passed (1280×800 touch and mouse, 1920×1080 mouse, 390×700 touch, each across Classic, Daylight, High Contrast and Night Vision). Exercised operator form, report status, JSON export, clear, vector-layer contract using a mock map and raster SVG creation with synthetic projections. These were not a full authenticated browser session or actual MapLibre rendering test.
- Synthetic upgrade from v0.3.141 preserved 14 snapshot sections and six SQLite databases across two restarts. Windows updater not executed.
- Complete archive CRC/manifest, previous-entry preservation and deterministic packaging are release gates. No official signing key, Windows installation, GitHub CI or physical hardware results claimed.

## Scope and limitations

Manual, on-demand fixed-beacon exercises only. Coordinates, true heading, offset, angular and positional uncertainty, frequency and timestamp are operator-entered. The displayed overlap is conditional on the entered bounds and an operator-defined local plotting window. Local planar approximation and independently relaxed half-planes may overestimate the overlap. Neither a point-source estimate nor a statistical confidence region is reported. Frequency equality does not verify transmitter identity. No automatic GPS/compass acquisition, directional-antenna capture integration, source tracking, calibrated uncertainty, persistent survey records, automated alerts or import. Explicit JSON exports contain private coordinates and are not encrypted. Actual vector/raster field map behavior, full Python regression, independent security review, Raspberry Pi performance and physical RF hardware remain unverified.

Feature files: `openrf/static/rf-bearing.js`, `openrf/static/app.js`, `openrf/static/raster-map-workspace.mjs`, `openrf/static/resource-manifest.json`, `tools/frontend_html/page-spectrum.html`, `tools/frontend_html/page-map.html`, script registration and generated frontend. Added `tests/test_rf_bearing_v3142.js` and `tools/check_rf_bearing_layout.py`; updated release identifiers, changelog, roadmap, feature inventory and documentation indices.
