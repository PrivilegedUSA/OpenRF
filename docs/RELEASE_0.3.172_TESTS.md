# OpenRF v0.3.172 — Feature Completion D3

Cumulative from supplied v0.3.171. Read-only offline Vault backup authentication and record comparison; no runtime API or database changes. [Operator guide](PERSONAL_VAULT.md).

## Local validation

- `python3 -m unittest discover -s tests -p test_vault_recovery_v172.py -q`: 12 passed. Bounded inputs, link/FIFO rejection, changed-file check, no-echo fallback and missing backend, real authenticated export, read-only/no-output behavior, disposable restore and rotation, changed records, tamper/wrong passphrase/invalid schema, empty representation, encrypted multi-store backup round trip and CLI status codes. Initial outer-backup fixture incorrectly used an output inside the source root; corrected fixture and reran all tests.
- `python3 -m unittest discover -s tests -p 'test_personal_vault_v35*.py' -q`: 23 passed (including authenticated HTTP regression).
- `python3 -m unittest discover -s tests -p test_vault_crypto_v353.py -q`: 6 passed.
- `python3 -m unittest discover -s tests -p 'test_local_recovery*.py' -q`: 32 passed.
- Total: 73 targeted Python tests, optional real crypto backend present. Four existing `tests/test_personal_vault*.js` Node scripts run successfully; simulations, not real browser acceptance. CI optional crypto job now includes D3.

## Changed files

`openrf/vault_recovery.py`, `tests/test_vault_recovery_v172.py`, `.github/workflows/openrf-linux.yml`, `docs/PERSONAL_VAULT.md`, `docs/BACKUP_AND_TROUBLESHOOTING.md`, `docs/FEATURE_COMPLETION_PLAN.md`, `docs/FEATURE_COMPLETION_REGISTER.json`, `tools/check_feature_completion.py`, generated audit, roadmap, README, changelog, release index and synchronized version files. No encryption changes or mandatory dependencies.

## Limits and next step

Read-only CLI only; no new GUI or live restore. Tests use synthetic data on local Linux; no independent crypto/security review, rendered-browser or native Pi testing, power-loss/durability, KDF calibration, full regression suite, Windows installation or GitHub CI result. Verification does not establish freshness, provenance beyond passphrase authentication, safe storage or memory erasure. Vault remains experimental: do not store real secrets yet. Next D4 verified update trust and enforcement safeguards; linked-store migration remains open.
