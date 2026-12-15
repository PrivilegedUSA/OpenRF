# OpenRF v0.3.196 — H7 Companion Flutter source and guest API contract

Cumulative release from v0.3.195. See [native plan](COMPANION_NATIVE_PLAN.md). No server runtime endpoint or database changes. Companion 0.1.0 is a separate source overlay, not a Pi application upgrade or an APK/IPA.

## Verification

- Four new Python contract checks passed: all 37 guest routes and mutation field inventory, valid/invalid shared fixtures for 62 models, generated model parity, Pi ZIP exclusion and real pinned loopback HTTPS guest operations (including actual structured response shapes and existing photo support when available).
- All 128 focused Python tests passed (39 Companion, 29 guest including four new contract checks, 45 Community, 15 release tests); four contract checks separately repeated successfully. All 356 JavaScript regression scripts passed. 714 managed Python sources compiled with Python 3.11 grammar check; generated HTML, version markers, API inventory, feature register and release history passed. Existing installed Pillow 13.0.0 is outside the supported optional range; photo tests passed locally. Standard Draft 2020-12 schema validation of all 62 fixtures and YAML parses passed. Pinned quality command unavailable due to missing Ruff; full Python suite/coverage, GitHub CI, Chromium, Windows installation and actual physical/native tests not run.
- Flutter SDK, Dart, Android SDK and Xcode unavailable here; source, CI workflow, generated Dart models and tests supplied, no claim of native compilation, installation or physical verification. H8 secure storage and pinned HTTPS adapter implementation plus both real phones are required before feed/messaging.
- Changed: docs/api OpenAPI and fixtures, tools/generate_guest_dart.py, tests/test_guest_contract_v196.py, release builder/CI exclusion, architecture and roadmap documentation, synchronized release metadata; separate companion/ project and workflow.

Reproduce: `python3 -m unittest discover -s tests -p test_guest_contract_v196.py -v`; in full repository with Companion overlay, `python tools/generate_guest_dart.py --check`. See companion/README.md present in overlay for native build/test steps.
