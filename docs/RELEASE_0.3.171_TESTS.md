# OpenRF v0.3.171 — Feature Completion D2

Cumulative from supplied v0.3.170. Adds stopped-app reviewed main database replacement and explicit rollback, private retained safety copies, and startup lock ordering. [Operator guide](BACKUP_AND_TROUBLESHOOTING.md).

## Local validation

- `python3 -m unittest discover -s tests -p 'test_local_restore_v171.py' -q`: 17 passed. Real Repository schema and full local server restart after restore; round trip, newer-data preservation, owner/guest side-store isolation, altered archives/recovery copies/receipts, incompatible schema, missing target, sidecars, active lock and startup order, unsafe lock link, disk-space and atomic-rename fault injection, CLI preview, encrypted archive and wrong passphrase.
- `python3 -m unittest discover -s tests -p 'test_local_recovery*.py' -q`: 32 passed.
- `python3 -m unittest discover -s tests -p 'test_local_backup*.py' -q`: 23 passed.
- `python3 -m unittest discover -s tests -p 'test_install_recovery*.py' -q`: 3 passed.
- `python3 -m unittest discover -s tests -p 'test_guest_security*.py' -q`: 4 passed.
- `python3 -m unittest discover -s tests -p 'test_local_auth.py' -q`: 13 passed.
- `python3 -m unittest discover -s tests -p 'test_shutdown_v307.py' -q`: 6 passed.
- Total: 98 targeted Python tests passed. Release identifiers, completion register, API inventory, history and complete ZIP checks run during packaging.

## Changed files

`openrf/local_restore.py`, `openrf/restore.py`, `openrf/server.py`, `tests/test_local_restore_v171.py`, backup guide, completion plan/register/checker/audit, roadmap, README, changelog, release history and synchronized release metadata/assets.

## Migration and limits

No schema migration, guest re-pair, API addition or automatic restoration. Only an existing same-name, exact-schema, owner-only main database can be replaced. Preview may create a lock file; the normal CLI takes it before initializing the database. Existing side-store credentials are not restored, but the main database can contain earlier embedded camera credentials and settings. Rollback keeps both generations, requires explicit confirmation, and is not a merge. Safety copies are plaintext. No whole-device recovery, linked-store consistency guarantee, independent security review, full regression, physical power-loss/removable storage test, Raspberry Pi, Windows installation or GitHub CI result claimed. Next D3 Vault recovery acceptance; verified update trust follows.
