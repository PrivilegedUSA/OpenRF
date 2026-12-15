# OpenRF v0.3.169 — Feature Completion C3

Cumulative from supplied v0.3.168. Guided onboarding, certificate trust export/reset, and same-identity participant recovery. See [guide](GUEST_PAIRING.md).

## Local validation

- `python3 -m unittest discover -s tests -p 'test_guest*py'`: 22 passed, including six new C3 tests. Covers real loopback HTTPS recovery and browser form, old-key and cookie invalidation, cancellation/expiry/restart, owner-only confirmation and cross-listener rejection, public leaf fingerprint and explicit trust, stopped-only certificate reset, old certificate rejection, and failure after revocation. Existing surveillance worker shutdown warning may be emitted; not a full surveillance acceptance claim.
- `python3 -m unittest discover -s tests -p 'test_survival_guest*.py'`: 29 passed.
- `python3 -m unittest discover -s tests -p 'test_local_backup*.py'`: 23 passed.
- Five Node fixture tests: `test_guest_recovery_frontend_v169.js`, `test_guest_security_frontend_v168.js`, `test_survival_tls_frontend_v277.js`, `test_survival_guest_board_frontend_v340.js`, `test_survival_guest_moderation_frontend_v341.js`; syntax check. These are not real browser engine tests.
- Release synchronization, route inventory, completion register, release history and complete bundle checks are run during packaging.

## Changed files

`openrf/guest_pairing.py`, `openrf/survival_tls.py`, `openrf/survival_sharing.py`, `openrf/routes/library.py`, `openrf/static/survival-library.js`, emergency fragment and generated HTML; new C3 Python and JS tests, extended C1/C2 tests; release metadata, route inventory, completion register/checker, roadmap, README, guide and changelog.

## Migration and limits

C2 keys remain valid unless explicitly recovered or revoked. No new schema; the recovery marker replaces the old key hash and keeps the account disabled until successful redemption. Certificate reset revokes all participants across addresses before rotating the selected certificate; sharing remains stopped. Public-only certificate export does not configure a client trust store. The owner must verify identity and trust out of band. Do not downgrade or restore an old authorization database. No actual phone or LAN/hotspot tests, full regression, independent review, Windows installation or GitHub CI result claimed. C initial software recovery foundation delivered; proceed to D backup/recovery, Vault and verified update trust boundaries; keep real client acceptance open for H.
