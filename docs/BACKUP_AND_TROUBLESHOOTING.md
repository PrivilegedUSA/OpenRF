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
