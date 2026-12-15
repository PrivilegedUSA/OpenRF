# OpenRF release ZIP format (required by Update-OpenRF.ps1)

Every future release must be named `OpenRF-vX.Y.Z.zip` and contain these at its root:

```
openrf-bundle.json
project/
  openrf/           # Python backend + local frontend
  tests/            # Python + JavaScript regressions
  tools/            # Linux/Pi build and optional device helpers
  .github/workflows/openrf-linux.yml
  README.md
  CHANGELOG.md
```

`openrf-bundle.json`:

```json
{
  "project": "OpenRF",
  "formatVersion": 1,
  "version": "0.3.196"
}
```

`project/` contains the installable Linux/Python OpenRF source and managed release files, including its archived Android sources under `legacy/` for reference. The updater copies managed paths into `C:\projects\OpenRF`, remembers which files it managed, and removes *previously managed* files that are no longer in a release. Other local files are not deleted. Reserved installer paths, local state, `.git`, and sensitive filenames are not allowed inside a bundle. ZIP entry paths are checked before extraction.

Keep **Update-OpenRF.ps1**, **Setup-OpenRF.ps1**, and **.gitignore** out of `project/` so future releases cannot overwrite the installer or its exclusions. The managed `.github/workflows/openrf-linux.yml` runs Python and JavaScript tests, not Android APK builds. Do not include credentials, personal scan logs, RNS identities, or signing keys in bundles.

## Update command

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\projects\OpenRF\Update-OpenRF.ps1'
```

The updater selects the most recently downloaded `OpenRF-v*.zip` in Downloads. To pick one explicitly, append `-ZipPath 'C:\path\OpenRF-v0.1.0.zip'`. To install without a GitHub push, append `-NoPush`.

The installer backs up overwritten/deleted managed files to `.openrf-state/backups/`. If an install fails while copying, it restores the prior files. A GitHub push failure leaves the local commit in place; rerun `git -C 'C:\projects\OpenRF' push origin HEAD` after fixing authentication/network access.

## Historical documentation layout (v0.2.350 onward)

Validation records before v0.2.320 are moved into version-range folders under `docs/releases/`; use the [release validation index](docs/releases/README.md) instead of old direct file paths. Previously managed copies at the former paths are expected to be removed by the updater, after backup. Actual Windows updater deletion and rollback for this migration have not been exercised in the development environment. Unmanaged local documents are not part of this migration.

The root changelog retains recent entries; six linked files preserve the older sequence. Preflight validates the history index and local Markdown destinations. Complete bundle verification checks that indexed records and archived changelog entries are present and that the bundled regional offline map remains included. Known generated caches, coverage outputs and installer artifacts are excluded from source releases; these filename rules are not a comprehensive secret scanner.

Optional detached release signature verification and private staging are documented in the [offline update guide](docs/OFFLINE_RELEASE_UPDATES.md). The ZIP format and existing updater are unchanged; the updater does not automatically enforce signatures.

The independently versioned native Companion is distributed as a separate source overlay. The Pi ZIP excludes `companion/` and `.github/workflows/openrf-companion.yml`; the updater must not manage those paths. Shared API schema and generation tooling remain managed Pi source. See [Companion native plan](docs/COMPANION_NATIVE_PLAN.md).
