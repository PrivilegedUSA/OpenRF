# OpenRF v0.3.129 — Phase 16B

Base v0.3.128. Expanded local unit conversions in existing Field Toolkit; see [guide](FIELD_TOOLKIT.md). No database, API, guest service, hardware or dependency changes.

## Validation

- Prior v0.3.128 complete archive verified (1,742 entries).
- All 315 JavaScript regression suites exited successfully; new conversion suite checked 16 categories, 95 units, 691 ordered unit-pair round trips, reference examples, temperature bounds, invalid identifiers, overflow and underflow. Prior scientific and specialized calculators passed.
- Six focused Python tests passed (Field Toolkit HTTP delivery, frontend bootstrap and release history). Full Python regression not rerun for this frontend-only patch.
- Isolated Chromium layout matrix passed 16/16 combinations (1280×800 touch and mouse, 1920×1080 mouse, 390×700 touch, all four themes). Tested actual generated markup and controller, unit selection, US gallon/liter conversion, swap, negative temperature, invalid temperature, clear, touch control bounds, no horizontal overflow and original Calculator/Radio tabs. Network requests blocked in fixture; not authenticated full browser or physical hardware testing.
- Synthetic upgrade from v0.3.128 passed: 14 snapshot sections, six SQLite databases per stage, two verified restarts. Windows updater not executed.
- 597 Python source compilation and best-effort 3.11 grammar checks, API inventory, generated frontend and appearance assets, synchronized release identifiers and 1,566 local documentation link checks passed.
- Existing deterministic release builder and complete verifier used; previous source entries retained.

## Outstanding

Full authenticated browser, native touchscreen/kiosk, Windows install, GitHub CI, physical hardware and independent review remain unverified. Numeric results are approximate, not a safety certification. Next: [Phase 16C](FIELD_EXPANSION_ROADMAP.md).
