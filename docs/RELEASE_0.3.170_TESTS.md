# OpenRF v0.3.170 — Feature Completion D1

Cumulative from supplied v0.3.169. New read-only isolated copy revalidation, including original archive verification, receipt correspondence, exact file inventory, private permissions, hashes and SQLite quick checks. See [guide](BACKUP_AND_TROUBLESHOOTING.md).

## Local validation

- `python3 -m unittest discover -s tests -p 'test_local_recovery*.py' -q`: 32 passed (13 new D1 cases, including actual Repository schema, saved synthetic session, encrypted copy, wrong passphrase, changed/missing files, wrong archive, unexpected sidecars, unsafe links/permissions, receipt tampering and CLI invocation).
- `python3 -m unittest discover -s tests -p 'test_local_backup*.py' -q`: 23 passed, including encrypted archive regression.
- `python3 -m unittest discover -s tests -p 'test_guest_security*.py' -q`: 4 passed, including guest authorization rollback isolation.
- Release identifier synchronization, feature completion register, API inventory, release history and complete ZIP validation run during packaging.

## Changed files

`openrf/local_recovery.py`, `tests/test_local_recovery_rehearsal_v170.py`, recovery guide, completion register/checker and generated audit, roadmap/plan, README, changelog, release record/index and synchronized version assets.

## Limits and next step

No live restore, data migration, schema change, credential migration or UI change. Backup coverage has not been expanded to omitted stores. Recovered data remains plaintext even when the archive was encrypted. Existing v1 ZIP and encrypted backup formats are retained. D2 guarded replacement/rollback, Vault acceptance and verified update trust remain open. No full regression, actual removable storage, Raspberry Pi, Windows installation, production migration, independent security review or GitHub CI result claimed.
