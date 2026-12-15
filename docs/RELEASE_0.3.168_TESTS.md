# OpenRF v0.3.168 — Feature Completion C2

Cumulative from supplied v0.3.167. Guest access security, persistent certificate identity and grant lifecycle. See [guest security guide](GUEST_PAIRING.md).

## Local validation

- `python3 -m unittest discover -s tests -p 'test_guest*py'`: 16 passed, including five C1 tests, four new C2 tests and guest recording shutdown tests (shutdown warning emitted in regression group, no failure).
- `python3 -m unittest discover -s tests -p 'test_survival_guest*.py'`: 29 passed.
- `python3 -m unittest discover -s tests -p 'test_local_backup*.py'`: 23 passed.
- C2 real loopback HTTPS exercises exact leaf trust and hostname checking, restart fingerprint stability, wrong SAN and corrupted identity refusal, explicit rotation, insecure directory refusal, browser sign-out and origin checks, individual suspension/resume, revoke-all, forget, C1 rejection and content rollback. Owner HTTP route tests reject participant credentials and exercise confirmed moderation. Authorization keys absent from private database plaintext; backup planning excludes private store.
- Four JavaScript fixture checks passed: `test_guest_security_frontend_v168.js`, `test_survival_tls_frontend_v277.js`, `test_survival_guest_board_frontend_v340.js`, `test_survival_guest_moderation_frontend_v341.js`; syntax check passed. Release identifiers, API inventory, completion register checked.
- Broad survival-library suite was attempted but did not obtain a complete result; no full suite claim. Windows installation, GitHub CI, native clients and real LAN/phones remain unverified.

## Changed files

`openrf/guest_pairing.py`, `openrf/survival_tls.py`, `openrf/local_backup.py`, `openrf/routes/library.py`, `openrf/static/survival-library.js`, emergency fragment and generated HTML, two new C2 test files and extended C1 test, release metadata and documentation/indexes. No private credentials or user data in bundle.

## Migration and limits

C1 participant keys intentionally invalidated once; re-pair. Existing library content untouched. No grants beyond own profile. Content archive exclusion does not protect against full OS snapshot rollback or downgrades. Self-signed certificate requires out-of-band verification and explicit supported client trust; no mobile trust-store installation, automatic discovery or new Community endpoints. Rotation remains manual. Real operational acceptance and independent review remain open. Next suggested C3: owner-friendly certificate/participant recovery controls and browser/phone onboarding validation, then batch D backup/update acceptance. See guide for operational instructions.
