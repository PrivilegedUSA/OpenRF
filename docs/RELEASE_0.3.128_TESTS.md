# OpenRF v0.3.128 — Phase 16A

Base v0.3.127. Initial local standard and scientific calculator in existing Field Toolkit; see [guide](FIELD_TOOLKIT.md). No database, API, guest service, hardware or dependency changes.

## Validation

- Prior v0.3.127 ZIP passed the existing complete structural verifier (1,739 entries).
- All 314 JavaScript regression suites completed through the final suite with no reported failures, including new parser/controller tests. Existing specialized calculator and explicit GPS/terrain context tests passed.
- Three focused Python HTTP/bootstrap tests passed (Field Toolkit local asset delivery, full startup asset inventory and host guards, startup script order); full Python regression was not rerun for this frontend-only patch.
- Isolated Chromium calculator matrix: 16/16 combinations, 1280×800 touch and mouse, 1920×1080 mouse and 390×700 touch across four themes. Tested actual generated markup, CSS and controllers, keypad fractions, typed scientific results, errors, 44px minimum key bounds, no horizontal overflow, and switching back to existing Radio tools. An initial touch cursor failure was corrected; final matrix passed. No authenticated browser or native touchscreen claim. New optional matrix wired into existing Linux browser CI; CI has not run this release.
- Synthetic upgrade from v0.3.127 preserved 14 snapshot sections, six SQLite databases per stage, two verified restarts. Windows updater not executed.
- 597 Python sources compiled and passed best-effort 3.11 grammar checks. Generated frontend and appearance CSS, synchronized versions, API inventory and 1,558 local documentation links checked.
- Release built with existing deterministic ZIP builder and complete archive verifier; prior archive entries retained. See changelog for scope.

## Outstanding

Native touchscreen/kiosk, authenticated full browser, Windows install, GitHub CI, independent security review and physical hardware remain unverified. Floating-point math is approximate, not arbitrary precision or symbolic arithmetic. Next: [Phase 16B](FIELD_EXPANSION_ROADMAP.md).
