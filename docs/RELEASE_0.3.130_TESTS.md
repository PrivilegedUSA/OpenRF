# OpenRF v0.3.130 — Phase 16C

Base v0.3.129 verified by complete release verifier (1,744 entries). Added ten manual camping/survival calculators and reused existing battery/solar tools. See [Field Toolkit guide](FIELD_TOOLKIT.md). No database, API, hardware, guest service or dependency changes.

## Validation

- All 316 JavaScript regression suites passed, including 68 new camping arithmetic, range, weather equation and invalid-input assertions. Existing RF, scientific and conversion calculators preserved.
- Six focused Python tests passed (Field Toolkit HTTP delivery, frontend bootstrap and release history; 16 subtests also passed). Full Python regression not rerun for this frontend-only patch.
- Synthetic upgrade from v0.3.129 passed: 14 snapshot sections, six SQLite databases per stage, two verified restarts. Windows updater not executed.
- 597 Python sources compile and pass best-effort 3.11 grammar checks; generated frontend, appearance and runtime assets, release identifiers and API inventory checked.
- Isolated Chromium layout and controller matrix passed 16/16 combinations (1280×800 touch and mouse, 1920×1080 mouse, 390×700 touch, all four themes). Actual generated markup and controller checked, including water results, invalid inputs, all new calculators, fuel unit-change clearing, touch target sizes, no horizontal overflow, and original Calculator/Conversions/Radio tabs. Network requests blocked in fixture; not full authenticated browser testing.
- 1,574 local documentation links passed. Deterministic builder and complete verifier used; source preservation checked.

## Limitations

Manual planning only; no inventory integration (16E), route integration, live weather or measured battery data. Inputs and outputs are approximate, not safety assurances. Heat index and wind chill have intentionally limited supported ranges; see the guide. Full authenticated browser, Windows installation, GitHub CI, native touchscreen/kiosk and physical hardware remain outstanding.

Next: [16D local music and video](FIELD_EXPANSION_ROADMAP.md).
