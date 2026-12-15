# Private data, backup and troubleshooting

## Know what must be backed up

The Windows updater's managed-file backup is not a complete field-data backup. The main database defaults to `~/.local/share/openrf/openrf.sqlite3` on the Linux side; `--db` may change it. Feature stores (mesh histories, maps and coverage caches, surveillance, personal library/archive files, saved content and other service settings) may use separate default or configured storage, including external disks. Browser-local preferences belong to the browser profile and origin. Record configured paths privately before updating or migrating. Keep source, data, credentials and signing keys separate; never commit backup archives or private files.

Before making a filesystem backup, stop OpenRF and any native writers using those paths, check that workers have actually exited, and use trusted local backup storage. Preserve the entire relevant directory tree, including any SQLite sidecars when present; never copy only a live SQLite main file and assume it contains all committed transactions. Use a consistent SQLite backup or quiescent snapshot. Do not delete WAL/SHM/journal files to bypass recovery checks. Verify backups on copies, retain multiple generations and keep passwords/keys securely separated. A release ZIP is not a data backup. External library, dataset and model copies may need considerable space and separate permission/retention review.

## Built-in encrypted main-database backup

The Emergency backup feature requires the optional `cryptography` package in the running interpreter. It snapshots the main SQLite database using the SQLite backup API, checks the snapshot and encrypts it. Current limit is 16 MiB for the database snapshot and 24 MiB for the encrypted envelope. Passphrases are 12–256 characters. It does not include external map caches, radio histories, other databases, library archives, media or browser storage. Keep a copy of the encrypted `.orfbak` and a strong passphrase separately. A lost passphrase is not recoverable by OpenRF.

Inspect a trusted backup without writing files (substitute the actual path):

```sh
python3 -m openrf.restore --preview --backup /path/to/private.orfbak
```

Only after verifying the preview, backing up existing data and stopping every OpenRF process, use the offline CLI to replace the existing main database. For a nondefault database, supply its actual `--db` path. The CLI prompts for the passphrase and exact confirmation `RESTORE OPENRF`; do not put secrets in arguments or paste the confirmation into an unattended script. Restore refuses outstanding SQLite sidecar files and retains a safety copy on successful replacement. Check the returned safety-copy path, restart and verify records. Never overwrite a database you cannot identify. See [restore implementation](../openrf/restore.py), [backup implementation](../openrf/emergency_backup.py) and [resource audit](PHASE_0H_RESOURCE_AUDIT.md). Test restores on disposable copies first. Survival Library portable exports are separate; see [library guide](SURVIVAL_LIBRARY.md).

## Troubleshooting by symptom

| Symptom | Safe next step |
|---|---|
| Updater reports a dirty Git tree | Inspect `git status` in the Windows project root and preserve local edits; never force-reset personal work to get an update through. See [bundle format](../BUNDLE_FORMAT.md). |
| Port unavailable / app won't start | Read the terminal error; check whether another OpenRF process owns the port. Select an unused local port if appropriate; do not bypass the database recovery lock. |
| Login fails / HTTP 401 | Use the current launch token for the chosen port, not one from a previous run. Verify runtime file permissions using [security guide](PHASE_0G_SECURITY.md); don't weaken permissions. |
| HTTP 403 | Check the exact loopback origin/Host and embedding restrictions. Do not disable auth or CSP. |
| Hardware absent / WSL | Check Linux-visible device inventory, permissions, supported firmware and adapter compatibility. Do not interpret missing or unsupported devices as zero RF activity. |
| No map features | Check selected style, local data availability and zoom/region; bundled regional data is not nationwide. See [offline maps](OFFLINE_MAPS.md). No-WebGL fallback is not a geographic basemap. |
| Native Kiwix failure | Review [library validation](SURVIVAL_LIBRARY_VALIDATION.md) and [security](PHASE_0G_SECURITY.md). Managed native reader can be disabled with `OPENRF_DISABLE_NATIVE_KIWIX=1`; do not expose the unauthenticated reader to other devices. |
| Optional feature unavailable | Inspect startup state through the authenticated `/api/device/features` and read the owning feature guide. Restart with corrected configuration; initialization is not physical readiness. |
| Corrupt database / storage I/O error | Stop writes, preserve copies and journal files, check storage health and seek recovery on a copy. Do not run destructive repair or restore over the only copy. |
| CI fails | Identify the failing step and release, save the relevant diagnostic, and reproduce with the [developer guide](DEVELOPMENT.md). A passing local test is not a passing GitHub run. |

When reporting failures, remove tokens, private paths, coordinates, message contents, SSIDs and personal data from logs and screenshots. Record whether the issue was seen in WSL, native Linux, Electron or physical Pi and whether optional modules were installed. Do not upload raw databases to reproduce an issue.

## Phase 15H — Local multi-store backup creation

Stop OpenRF, native workers and external dataset writers first. Run in the WSL/Linux project directory. Create a dedicated private destination outside the data and configured library roots on a trusted filesystem supporting Linux permissions, hard links and directory fsync. Use a fresh archive filename. For a nondefault main database add `--db /actual/path.sqlite3`. Do not delete SQLite sidecars to make a backup pass.

```sh
mkdir -m 700 -p "$HOME/openrf-backups"
python3 -m openrf.local_backup --output "$HOME/openrf-backups/field-backup.orfbackup" --include records vault maps coverage library recordings sdr public_mesh --preview
python3 -m openrf.local_backup --output "$HOME/openrf-backups/field-backup.orfbackup" --include records vault maps coverage library recordings sdr public_mesh
```

Default selection is `records`: main database (including embedded journal media and module records), separate mesh nodes/history, trails, library index, and Reticulum message history. Optional groups: `vault` (existing encrypted vault file, no decryption), `maps` (known maps, maps-vector and assets directories (supported map formats and named map catalogs only)), `coverage` (cellular reference and FCC packs), `library` (configured root matching recorded storage identity, recognized library formats only), `recordings`, `sdr`, `public_mesh`. The archive contains relative member names and SHA-256 checksums, sizes, selected/omitted groups, missing expected files and private library path metadata. Extensions are scope filters, not guarantees that content is harmless or free of secrets. Review selected stores privately. The main DB and other selected files may contain personal data and credentials; treat the entire archive as sensitive. No automatic upload, credential directory sweep, native identity export or browser storage backup.

Preview acquires the existing recovery lock (which may create its lock file). Creation repeats and compares the preview inventory under the lock and requires typing `CREATE PRIVATE BACKUP`. It refuses existing destinations, sidecars on selected SQLite databases, unsafe linked paths, nested mounts, inventory changes and insufficient reported space. Copy is quiescent byte-for-byte, not an online database snapshot or a SQLite integrity check. The lock does not control arbitrary external writers; stopping them is mandatory. Files are streamed, hashed and checked for stat changes; selection is rescanned before publication. Missing optional stores and excluded files are reported. Limit: 100,000 entries, 16 directory levels and 256 GiB logical data; ZIP64 is permitted for private data archives, not release bundles. Forced process termination can leave a private `.openrf-backup-*` temporary file; remove only after confirming no backup process is running. Actual removable disk behavior is untested.

**A `.zip` destination is unencrypted; the recommended `.orfbackup` destination uses optional authenticated encryption.** Use trusted encrypted storage and retain existing encrypted Emergency and Vault workflows. Browser profile, Reticulum identity/keys, LXMF runtime, external routing, models/education, custom external coverage workspaces, vector override outside a custom database parent, other unrecognized files and OS credentials need separate private backup. No software-author signature. Phase 15I provides independent verification and isolated recovery below; Phase 15J adds passphrase-based authentication and encryption. Do not extract over live data. Retain multiple generations and test recovery on disposable copies before relying on any backup.

## Phase 15I — Verify and recover an isolated copy

Use the Linux/WSL terminal. Only use archives from trusted sources; hashes alone detect corruption but do not authenticate a plaintext backup. Encrypted envelopes additionally authenticate all ciphertext with the passphrase-derived key. Verification is read-only and checks exact inventory, allowed paths, sizes, CRC and SHA-256. It does not prove database health, completeness, app compatibility or authenticity. It supports the Phase 15H single-disk, uncompressed local ZIP format (including ZIP64) and the Phase 15J encrypted envelope around that format, not encrypted Emergency or Vault exports. The verifier bounds member count, total bytes, manifest size and central directory size before parsing; exceptionally large metadata (over 128 MiB per manifest or central directory) requires separate manual review.

```sh
python3 -m openrf.local_recovery --backup "$HOME/openrf-backups/field-backup.orfbackup"
python3 -m openrf.local_recovery --backup "$HOME/openrf-backups/field-backup.orfbackup" --destination "$HOME/openrf-backups/recovered-copy"
```

The destination must not exist, and its parent must be owned by the operator with no group/other access (0700 recommended). Use a trusted Linux filesystem outside all live data and library roots. Review the inventory and type `RECOVER PRIVATE COPY`. The command rechecks the reviewed manifest and every copied member, checks free space, creates private files and performs read-only SQLite quick checks on the main database and supported SQLite/MBTiles files. It publishes `RECOVERY-COMPLETE.json` only after copying and checks finish. No archive-supplied absolute path is used as a destination. Recovery does not start OpenRF or write to existing files. If interrupted forcibly, a directory without a valid completion receipt is incomplete: never use it as a recovery source; keep the original archive and retry into a fresh directory. Normal errors clean up the new copy only.

`data/` contains the archived local stores; `library/` contains selected external library documents. The original library root metadata is informational only; recovered library indexes can retain original paths and filesystem identities. Do not launch the recovered database or point OpenRF at it until you have reviewed and reconfigured external references, missing/excluded stores and credentials. For actual replacement, stop all OpenRF processes and native/external writers, retain the current data directory and SQLite journals separately, and plan migration of reviewed stores on a disposable copy before moving anything into production. Do not merge arbitrary SQLite sidecars or replace a live database. Automatic in-place multi-store restore and rollback are not implemented in this batch; the isolated copy avoids changing live data and leaves the original available. Existing encrypted Emergency and Personal Vault workflows remain separate and unchanged.

Plain ZIPs and recovered files remain unencrypted; keep them on trusted encrypted storage. Native Windows, removable drives, actual production migration and Raspberry Pi validation remain outstanding.


## Phase 15J — Encrypted local backup and private data protection

Use the `.orfbackup` extension in the examples above to enable encryption. Install the optional `cryptography` dependency in the same Python environment (the existing `encrypted-backup` extra) if not already available. No mandatory dependency or automatic download is introduced. Preview needs no secret; creation prompts twice for a 12–256 character passphrase through a non-echoing terminal, then asks for the existing explicit creation confirmation. Use a long, unique passphrase and store it separately in a safe place. Lost passphrases cannot be reset. Do not put secrets in arguments, environment variables, scripts or chat logs. Verification and recovery prompt for the archive passphrase; wrong passphrases, altered frames, truncation and invalid structure fail closed. A `.zip` filename deliberately selects legacy plaintext creation with a warning. No fallback from encryption to plaintext is allowed.

The experimental versioned envelope is `OpenRF-backup-v1` followed by NUL, a fresh 16-byte salt and 4-byte nonce prefix. PBKDF2-HMAC-SHA256 (600,000 iterations, domain-separated by the magic) derives a 32-byte key. The existing ZIP is streamed directly into 1 MiB AES-GCM frames (16-byte tags), with a unique 64-bit big-endian frame counter appended to the nonce prefix. AAD binds the header, counter and final flag. A mandatory final frame is strictly shorter than 1 MiB (possibly zero bytes); its tag authenticates the stream ending and position. The reader validates size bounds and authenticates every frame before ZIP parsing or recovery output, then reauthenticates frames on random access. No temporary plaintext ZIP is written; only bounded plaintext chunks and ZIP metadata are held in memory. Archive length, header and filesystem metadata are not hidden. Recovery writes ordinary plaintext files and a private receipt. The passphrase authenticates possession of the secret, not software authorship or the identity of a specific person. The format composition has not received independent security review; test disposable backups and retain other backup methods.

### Permission and export review (source-level, not a device audit)

| Boundary | Current protection and operator action |
|---|---|
| Local authentication | Per-launch token is written with private file permissions by `local_auth.py`; retain loopback administration and separate guest access. Do not copy tokens or expose the admin API. |
| Personal Vault | `personal_vault.py` uses private directories/files and its own authenticated envelope. The multi-store backup copies ciphertext, not an unlocked Vault; the Vault passphrase is still needed separately. |
| Main SQLite, mesh history, trails, library and media | Ordinary files are not automatically encrypted. Restrict filesystem access; choose OS-level volume encryption appropriate to Linux/WSL and the actual storage device. Existing backups, sidecars, caches, logs and external copies may contain sensitive data. |
| Backup and recovery | Private 0600 archive files, no-overwrite publication, 0700 recovery parent and fresh private files; no blanket permission changes on live data. Some Windows-mounted or removable filesystems cannot enforce Linux permissions. Use trusted storage and verify permissions on the real target. |
| Other exports and guest sharing | Existing domain exports may be plaintext (CSV, JSON, GPX, ZIP, media); only deliberately selected guest content should be shared. Review exports before transfer; do not assume this backup feature encrypts other exports. |
| Secrets and exclusions | No generic credential sweep, automatic upload or browser profile copy. A selected database or document can still contain embedded credentials or private content. Inventory and recovery reports include sensitive paths and metadata; do not publish them. |

This feature does not protect an unlocked system against malware, root, other processes with equivalent access, memory/swap inspection, or physical access to an unencrypted live volume. It does not securely erase files, encrypt existing ZIPs, alter existing databases, manage operating-system encryption or rotate existing Vault passwords. No blanket permissions, confidentiality or security certification is claimed. Use OS encryption for live data and recovered copies, keep separate backup generations, and test recovery before reliance.

## Feature Completion D1 — Repeat an isolated recovery rehearsal (v0.3.170)

After verifying and recovering an archive as described above, retain the original archive and check the completed copy again before considering a migration. Stop all writers to the recovered directory and do not launch OpenRF against it. In WSL or Linux:

```sh
python3 -m openrf.local_recovery --backup "$HOME/openrf-backups/field-backup.orfbackup" --check-copy "$HOME/openrf-backups/recovered-copy"
```

The new command prompts for the original archive passphrase where applicable, checks the archive itself and all recovered member hashes, requires the matching completion receipt, checks the exact directory inventory and private permissions, and repeats SQLite quick checks. Unexpected files (including SQLite sidecars), directories, links, missing files and changed files fail the check. It reports the checked files and SQLite files by selected group, missing and excluded stores, archive authentication status, and `live_restore_performed: false`. No new receipt or other file is written; a relocated copy can be checked against the original archive. A successful check is evidence for this isolated copy at the time of checking, not a claim of complete backup coverage or proof that the application can safely be launched from the directory.

The authorization stores introduced in Feature Completion B/C are not part of the allowlisted archive; do not restore browser owner credentials, participant grants or TLS private keys from stale snapshots. This does not remove embedded secrets from selected databases (including legacy guest records) or protect against a whole-OS rollback. Library roots, field journal attachments and other external or omitted stores still require a separate recovery plan; verify private storage, external references and the appropriate version before any migration. Treat plaintext ZIPs and recovered files as sensitive and use encrypted storage. Concurrent external modification, OS compromise and untrusted archive origin are outside this check's guarantees. It does not change the existing Emergency or Vault backup formats. D2 adds the scoped stopped-app workflow below; do not overwrite live data based on the D1 report alone.


## Feature Completion D2 — Controlled main-database restoration and rollback (v0.3.171)

**Experimental operator CLI, not an automatic update step.** This replaces only an existing main SQLite database; it does not create a missing target or replace separate library indexes, map files, recordings, radio histories, Vault files, browser or guest authorization stores, or native service identities. The main database itself can contain camera credentials, schedules, linked records and private content; an older snapshot can bring back earlier values. Review all such records, links and device-control settings before resuming normal service. A whole-device or linked-store restore is not yet supported. The existing Emergency-specific encrypted restore remains separate.

1. Stop OpenRF, native workers, other SQLite clients and all external writers. Make independent backups and use trusted Linux storage with working permissions, atomic rename and directory fsync. Do not delete WAL, SHM or journal files to bypass checks. Test on disposable data first.
2. Use D1 to verify your own trusted archive and recover into a fresh private directory outside the live data directory. For a custom database, append `--db /actual/path.sqlite3` to the commands below. The archived basename and exact SQLite schema (including schema SQL, application ID and user version) must match the existing target. Cross-version migrations, damaged or missing targets and mismatched schemas are refused; seek isolated/manual recovery instead.
3. Preview the replacement. This may create the advisory lock file but does not modify the database:

```bash
python3 -m openrf.local_restore --backup "$HOME/openrf-backups/field-backup.orfbackup" --recovered "$HOME/openrf-backups/recovered-copy"
```

4. Only after reviewing the paths, hashes and limitations, run the same command with `--apply`. It prints a fresh plan and requires typing `RESTORE MAIN DATABASE` in an interactive terminal. Encrypted archives require the non-echoed passphrase; plaintext archives lack source authentication. The tool repeats the review under the lock, checks source and target changes, checks available space, creates private byte-for-byte safety and replacement files, checks both SQLite copies and the archive member, writes a durable rollback receipt before replacement, then atomically replaces the main file. No service is started. The normal OpenRF CLI now acquires the same lock before database initialization; arbitrary native or third-party writers are not controlled by that lock.
5. Record the returned `rollback_directory` privately. It contains `before.sqlite3` and `ROLLBACK.json` under a unique `.openrf-main-restore-*` directory adjacent to the main database. Both are plaintext and require protection. Do not edit them. Verify linked stores, camera credentials, schedules and other settings before restarting. Keep independent archive generations.

To roll back, stop all writers again and use the actual returned directory (example placeholder):

```bash
python3 -m openrf.local_restore --rollback "$HOME/.local/share/openrf/.openrf-main-restore-REPLACE_WITH_ACTUAL_ID"
```

Preview is the default. Add `--apply` and type `ROLL BACK MAIN DATABASE` only after reviewing the current and saved hashes. If newer records exist, rollback replaces them but keeps a new private safety copy; this is not a merge. The original rollback directory is retained. Receipts are local integrity metadata, not signed trust anchors. Never accept an untrusted receipt or rollback directory. Keep all copies protected and manage retention manually.

If interrupted or any error occurs, **keep OpenRF stopped**. A transaction directory may contain partial files without a receipt; do not use it for rollback. A complete receipt is written before publication, so it does not prove replacement occurred; compare the live database hash to `before_sha256` and `after_sha256` in the receipt. If it matches neither, or any disk error occurred, preserve all files and obtain assistance before restarting. The CLI does not automatically revert an uncertain post-publication outcome or silently delete safety files. Real power-loss durability, removable storage, Windows-mounted filesystem behavior, full linked-store reconciliation and independent review remain unverified. No HTTP endpoint or graphical restore button is provided.


## Feature Completion D3 — Personal Vault recovery checks (v0.3.172)

For a backup including the optional `vault` group, D1 validates the archive and recovered file bytes, not the inner Vault authentication or record schema. After isolated recovery, use `python3 -m openrf.vault_recovery --backup /private/recovered/data/openrf.sqlite3.personal-vault/vault.orfv` (adjust the database basename to the actual recovered path). Enter the separate Vault passphrase, even if the archive was encrypted. Optionally add `--compare /private/openrf-vault-backup.orfv` to compare all records with an independent export. No live data is replaced; an older valid backup is not necessarily current. Keep copies private, use an interactive terminal and disposable data only. See [Personal Vault D3 guide](PERSONAL_VAULT.md).
