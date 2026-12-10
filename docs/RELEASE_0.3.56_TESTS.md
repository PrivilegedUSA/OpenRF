# OpenRF v0.3.56 — Phase 9D

Baseline v0.3.55. Experimental authenticated ciphertext download, missing-only restore and passphrase rotation. No forgotten-passphrase reset or overwrite. Disposable data only. See [vault design](PERSONAL_VAULT.md).

Changed: vault manager, router request limit, settings HTML/JS, recovery tests, crypto CI, release markers, documentation. No new routes, mandatory dependencies or database migrations.

Validation: all 24 vault tests passed (5 new recovery tests, 19 prior vault/crypto tests). Focused existing Python suites: router 18, local auth 13, release version 1, release history 3, emergency 16; total 75 Python tests. All 262 JavaScript suites passed, including the new recovery UI simulation. 480 Python sources compiled and passed Python 3.11 grammar checks. Generated HTML, synchronized version, API inventory and release history checks passed. Installed wheel smoke passed, including authenticated startup, reduced profile and 320 verified package files. Full Python regression and rendered-browser checks not run.

Recovery only creates a missing vault; existing or corrupt vaults are never automatically replaced. Backup/rotation require an active verification session and passphrase, and all three operations lock afterward. The vault-only request limit rises from 128 KiB to 768 KiB to transport bounded base64 ciphertext; content limits are unchanged. No forgotten-passphrase reset, automatic backup, secure deletion or rollback guarantee. Actual browser downloads, near-limit recovery over HTTP, physical power-loss recovery, native Pi performance, Windows-mounted filesystems, independent security review and GitHub Actions remain unverified. Use disposable test data only.
