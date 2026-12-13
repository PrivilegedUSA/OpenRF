# OpenRF v0.3.136 — Phase 16I

Initial Emergency Medical ID. One additive table, no mandatory dependencies. See [Field Toolkit](FIELD_TOOLKIT.md).

Six focused synthetic tests passed (nine subtests): default privacy, explicit field projection, revision validation, restart persistence, disable/delete, HTML escaping, recovery and HTTP/guest isolation.

Limits: explicit persistent disclosure on the local listener only; no native lock screen, QR, medical verification, or automatic contacts. Printed copies are not revocable; main database and restored cards are not encrypted at rest by this feature. No physical hardware, Windows installation or GitHub CI validation. Next 16J local storm and fire-weather monitoring.

## Related validation and packaging

- 78 related Python tests passed in two runs (42 plus 36), including the six Medical ID tests, local authentication, exact/pattern route gates, static resources, release history/version/builder, schedules, supplies and trips. The new HTTP test uses a real disposable loopback listener and separate active guest listener with synthetic content; it verifies disabled, enabled, revoked, unauthenticated, cross-site, embedding and guest cases. The backup/recovery test preserves a disabled selected-field card. No full Python regression.
- All 321 existing JavaScript test files passed. All 16 isolated Chromium combinations (1280×800 touch and mouse, 1920×1080 mouse, 390×700 touch, each in four themes) passed using synthetic API responses; exercised selection, clearing unselected values, explicit consent, disable, delete, private print link visibility, tab-exit clearing and horizontal overflow. Reproduce with `python tools/check_medical_id_layout.py --chromium /usr/bin/chromium`. No full authenticated browser or physical printing test.
- Synthetic upgrade from v0.3.135: 14 snapshot sections, six SQLite databases per stage, two verified restarts; Windows updater not executed. Python compilation/3.11 grammar (613 files), release history (405 records, 1,627 links), generated HTML, appearance, release identifiers and API inventory (479 declarations including 58 patterns) passed.
- Changes: new `openrf/medical_id.py`, additive SQLite initialization, three authenticated API declarations, exact opt-in document handler, private form and script, Field Toolkit integration, feature directory, resource manifest, generated HTML/theme stylesheet, tests, isolated layout tool and documentation/version metadata. No updater, Vault or guest server changes. QR and native lock-screen integration outstanding; print output is wallet-width, not guaranteed to fit a single card. Disable or delete does not retract prior copies; restored enabled settings may expose the selected card again. Independent security review outstanding.
