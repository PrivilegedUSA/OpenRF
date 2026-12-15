# OpenRF v0.3.167 — Feature Completion C1

Cumulative from uploaded v0.3.166. See [guest pairing guide](GUEST_PAIRING.md). Existing owner auth and legacy guest portal retained; no new mandatory dependency. New table is created on explicit pairing start only.

## Local checks

- Five new real loopback HTTPS and HTTP integration tests passed, covering certificate fingerprint comparison, one-time invitation, expiry/replacement, restart, revocation, browser cookie and escaped labels, duplicate/invalid JSON, origin/host rejection, self-only access, storage failure and cross-listener owner/participant credential refusal. Run `python3 -m unittest discover -s tests -p 'test_guest_pairing_v167.py'`.
- 29 existing survival guest Python tests passed; existing board/moderation JavaScript tests passed. Full suite, real authenticated graphical flow and real phones/LAN not verified.

## Changed files

`openrf/guest_pairing.py`, `openrf/survival_sharing.py`, `openrf/routes/library.py`, `openrf/static/survival-library.js`, `tools/frontend_html/page-emergency.html`, generated index, `tests/test_guest_pairing_v167.py`, release identifiers, roadmap, changelog and completion register/generator. No user data included.

## Limits / next

C1 only: fixed self-profile grant, temporary certificate, manual invitation and returning browser key, no native apps or shared content. C2 should address lifecycle and certificate trust, guest access policy and recovery/backup revocation before Community. No production security certification, hardware, Windows installation or GitHub CI claim. See guide for constraints.
