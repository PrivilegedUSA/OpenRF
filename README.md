# OpenRF — Offline-first navigation and RF field toolkit

OpenRF is a free, open-source Linux application for local RF investigation, navigation, field information and emergency preparedness. The primary target is a portable Raspberry Pi touchscreen device; Windows 11 with Ubuntu WSL is a development and software-test environment. This is not an Android application.

**Development status:** v0.3.31 begins [Radio Propagation 6A](docs/RADIO_PROPAGATION.md) with explicit local point-to-point terrain profiles; v0.3.30 corrects the browser-only Network Toolkit fixture request guard without changing production security; v0.3.29 completes [Offline Area Manager 5G](docs/OFFLINE_AREA_MANAGER.md) with a selected-area local readiness inventory, without certifying geographic coverage; v0.3.28 adds [validated side-by-side regional raster updates (5F)](docs/OFFLINE_AREA_MANAGER.md), preserving the original package for manual rollback; v0.3.27 adds [bounded local raster integrity and selected-area slot checks (5E)](docs/OFFLINE_AREA_MANAGER.md); v0.3.26 adds [resumable bounded USGS area acquisition (5D)](docs/OFFLINE_AREA_MANAGER.md), with a persistent private checkpoint, pause, explicit resume and discard; v0.3.25 adds [raster storage planning and available-space checks (5C)](docs/OFFLINE_AREA_MANAGER.md); v0.3.24 adds [offline state and county region presets (5B)](docs/OFFLINE_AREA_MANAGER.md), with editable bounds and saved provenance; v0.3.23 begins [Offline Area Manager 5A](docs/OFFLINE_AREA_MANAGER.md) with selected-area local raster metadata comparisons; v0.3.22 adds [Map Intelligence 4I](docs/MAP_INTELLIGENCE.md), a local snapshot inventory across all 13 reference layers with unified freshness, attribution and cache availability; v0.3.21 adds [Map Intelligence 4H](docs/MAP_INTELLIGENCE.md) with offline hiking trail segments and reported elevation points; v0.3.20 adds [Map Intelligence 4G](docs/MAP_INTELLIGENCE.md) with offline hospital and emergency shelter references; v0.3.19 adds [Map Intelligence 4F](docs/MAP_INTELLIGENCE.md) with offline reported road closures and restrictions as points and segments; v0.3.18 adds [Map Intelligence 4E](docs/MAP_INTELLIGENCE.md) with offline water-source points, reported potability categories and conservative warnings; v0.3.17 adds [Map Intelligence 4D](docs/MAP_INTELLIGENCE.md) with independent public land boundaries and campground points cached offline; v0.3.16 adds [Map Intelligence 4C](docs/MAP_INTELLIGENCE.md) with separate earthquake event and flood area offline snapshots; v0.3.15 adds [Map Intelligence 4B](docs/MAP_INTELLIGENCE.md) with local wildfire and evacuation GeoJSON snapshots, source timestamps and non-live warnings; v0.3.14 begins [Map Intelligence 4A](docs/MAP_INTELLIGENCE.md) with a bounded local amateur repeater directory and offline reference markers; v0.3.13 completes the planned Network Toolkit software batches with [opt-in local history and comparisons](docs/NETWORK_TOOLKIT.md); v0.3.12 adds [wireless channel analysis](docs/NETWORK_TOOLKIT.md) and v0.3.11 adds authorized connectivity diagnostics; v0.3.10 delivers [Network Toolkit 3A](docs/NETWORK_TOOLKIT.md), an explicit passive local network inventory; v0.3.9 corrects the authenticated browser smoke test without relaxing CSP; v0.3.8 delivers [Field Journal 2E](docs/FIELD_JOURNAL.md): opt-in historical map layer, location/media/link presence filters and private ZIP export, retaining linked local records, private media, optional GPS/manual locations and the stacked text journal, following [Field Toolkit 1B](docs/FIELD_TOOLKIT.md). The v0.3.0 foundation milestone closed the planned Phase 0 and Phase 0P batches after the operator confirmed v0.2.350 installation and CI and deferred another independent review. Native compass, native Kiwix isolation, native installers, physical hardware and other environment-specific validation remain incomplete. See the [roadmap](ROADMAP.md), [acceptance decision](docs/PHASE_0P_ACCEPTANCE.md) and [changelog](CHANGELOG.md). Software checks are not hardware or security certification.

## Quick start

Core runtime: Python 3.11 or newer on Linux. No mandatory third-party Python runtime packages. Hardware, online services, native readers and optional integrations have additional requirements. Node.js is needed for JavaScript development tests, not for the source server.

From an existing Windows installation, download the latest cumulative ZIP to Downloads and run in PowerShell:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\projects\OpenRF\Update-OpenRF.ps1'
```

The updater is installed separately; it backs up managed files, commits and pushes by default. See [bundle format and updater details](BUNDLE_FORMAT.md), including `-NoPush` and `-ZipPath`. A push starts CI, not a guarantee of success. For a new source checkout on Linux, enter the directory containing `openrf/` and `pyproject.toml` (the `project/` directory in a release ZIP). From an existing Windows install in WSL:

```bash
cd /mnt/c/projects/OpenRF
python3 -m openrf
```

Open `http://localhost:8765` in your browser. Log in as `openrf` with the per-launch password from the Linux console's printed password-file path. For the default port, retrieve the password in a second Ubuntu terminal with `cat "$HOME/.local/share/openrf/runtime/admin-8765.token"`. Keep credentials private. Stop with Ctrl+C in the server terminal. `--port` selects another local port and `--db` selects an alternate SQLite database; neither exposes the API to the network. Default database: `~/.local/share/openrf/openrf.sqlite3`. Other feature data may have separate private storage locations; do not assume one database contains everything.

On Raspberry Pi OS, use the same Linux source launch command in your source directory with a suitable Python interpreter. Native hardware, kiosk and power testing remain outstanding. [Native desktop/installer notes](docs/NATIVE_BROWSER_PI.md) explain the optional Electron path; do not assume prebuilt Debian downloads match current source.

## What is available

The application includes local observations and sessions, map and navigation workspaces, wireless/SDR and radio controls, mesh messaging, cellular reference layers, emergency and survival tools, surveillance, weather, Field Toolkit calculators, Field Journal notes, and a restricted web browser workspace. Many features require user-provided data, supported Linux-visible devices or explicit online operations. See the [feature inventory](docs/FEATURE_INVENTORY.md) for boundaries and links to setup instructions. Offline-first is not a promise of nationwide offline data out of the box.

## Privacy and safety

The administrative server binds to IPv4 loopback and requires per-launch authentication. Do not forward it to the LAN or internet. Keep investigation data, credentials, signing keys and personal records out of Git and release ZIPs. Online map/search/download features may contact their selected providers; inspect permissions before enabling them. Optional hardware must be owned or authorized. RF observations are not proof of identity or transmitter position; never treat a model, demo or stale measurement as live evidence. Use lawful radio operation and do not interact with the UI while driving. Native Kiwix has a separate outstanding isolation issue; see [security notes](docs/PHASE_0G_SECURITY.md).

## Development and releases

See the [contributor guide](CONTRIBUTING.md), [developer workflow](docs/DEVELOPMENT.md), [private API guide](docs/API.md), [dependency inventory](docs/DEPENDENCIES.md) and [backup and troubleshooting guide](docs/BACKUP_AND_TROUBLESHOOTING.md).

```bash
bash tools/test-openrf-linux.sh
python3 tools/check_release_bundle.py
```

These run software tests and exercise a disposable cumulative source archive; they do not push or install. Optional pinned tools, wheel/deb checks, browser tests and coverage are described in [packaging](docs/PHASE_0J_PACKAGING.md) and [browser/coverage](docs/PHASE_0K_BROWSER_COVERAGE.md). See [architecture](docs/ARCHITECTURE.md) before changing the backend or frontend. Preserve the cumulative release format and canonical version in `openrf/__init__.py`.

## License and history

Original OpenRF source: [GPL-3.0-or-later](LICENSE). Third-party components and data have separate [notices](docs/THIRD_PARTY.md) and [map attributions](docs/OPENRF_MAP_STYLE_NOTICES.md); redistribution review is not complete. [Archived Android source](legacy/README.md) is retained for reference. The [historical README through v0.2.330](README_HISTORY.md) is a historical snapshot (links updated), not current instructions. [Changelog](CHANGELOG.md) and [indexed release records](docs/releases/README.md) retain the detailed history.
