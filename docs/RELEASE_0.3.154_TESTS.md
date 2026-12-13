# OpenRF v0.3.154 — Phase 18G

Initial [offline translation](OFFLINE_TRANSLATION.md): built-in English–Spanish phrasebook, optional local Argos CLI adapter, explicit consent, reviewed English transcript handoff and large-text output. All seven Phase 18 initial batches delivered; next 19A. [Recent feature maturity](RECENT_FEATURE_MATURITY.md) distinguishes usable software scope from remaining integration/acceptance. No mandatory dependencies, migration or background service. Two private API endpoints. Device Security workstream remains after Phase 19 before Phase 20.

## Validation

- Input v0.3.153 manifest and CRC passed.
- 31 focused and related Python tests and 625 subtests passed (translation, router, HTML, bootstrap and static resource access). Synthetic executable only.
- All 339 JavaScript test files passed, including new payload and phrasebook tests.
- All 16 isolated Chromium viewport/theme combinations passed (1280x800 touch-capable and mouse, 1920x1080 desktop and 390x700 touch-capable across all four themes). Fixture HTTP responses; phrasebook without requests, consent gating, translation display, large text, edit invalidation, transcript handoff and workspace-exit clearing exercised. No authenticated full-app browser test or actual touch hardware.
- Synthetic upgrade from byte-matched v0.3.153 archive preserved 14 snapshot sections and six SQLite databases per stage across two verified restarts.
- Existing release builder, manifest, CRC, deterministic build and previous entry inventory checked separately.

## Limits

No real Argos inference, installed model, actual disconnected runtime, Windows installation, GitHub CI, physical device or full Python regression verified. Local engine is not a sandbox; language coverage depends on separate trusted packages. No automatic download, cloud fallback, message transmission or speech conversation. See guide.
