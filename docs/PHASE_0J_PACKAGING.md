# Phase 0J — Packaging and development tooling

## v0.2.320 scope

Add PEP 517/621 Python project metadata with the canonical version in `openrf/__init__.py`, Python >=3.11, GPL-3.0-or-later for original source, no mandatory runtime dependencies, and an `openrf` console entry point. Preserve all source launchers, Electron installer metadata, generated HTML, bundled map/glyph files and local data conventions. This is local packaging groundwork; the updater ZIP remains the supported cumulative release. No PyPI upload or new Debian builds.

The extras declare already-used integrations, not pinned or validated dependency combinations:

| Extra | Python distributions | Purpose |
|---|---|---|
| meshtastic | meshtastic, PyPubSub | Meshtastic SDK |
| meshcore | meshcore | Companion SDK |
| reticulum | rns, lxmf | Reticulum messaging |
| serial | pyserial | Native serial radio |
| radio-bluetooth | benlink | Supported Bluetooth radio integration |
| encrypted-backup | cryptography | Encrypted emergency backups |
| coverage-compiler | pyshp, pyproj, shapely | FCC data compilation, not viewing |
| packaging | build, setuptools | Local developer tools only |

Native executables (Kiwix, Kolibri, FFmpeg, RTL-SDR, rtl_433, NetworkManager, Valhalla, etc.) are still separate system installations; extras cannot establish hardware readiness. Do not install all extras indiscriminately. Optional dependency versions, ABI/platform compatibility, and native prerequisites still need testing. Normal source startup needs no pip installation.

## Consistent checks

On Linux/WSL, from the source directory:

```sh
bash tools/test-openrf-linux.sh
```

The existing PowerShell `tools/Test-OpenRF.ps1` wrapper runs that same command. Both Python 3.11 and 3.14 GitHub CI jobs invoke it, with Node 22. It checks Python source including tests/tools, generated HTML, all Python unit tests, shell scripts, first-party JS and Electron syntax, and all JavaScript suites. No git push or automatic package installation is performed by the local preflight.

`python3 tools/check_project_sources.py` compiles sources in memory and checks the metadata. `ast.parse(feature_version=(3,11))` is **best effort**, not a replacement for Python 3.11: newer interpreters may still accept some newer syntax, including PEP 701 f-string quoting. Real Python 3.11 CI remains authoritative. Existing tests preserve older release-specific assertions.

## Local wheel verification (optional developer task)

In an isolated development Python environment with pip and setuptools >=77 already installed:

```sh
python3 tools/check_python_package.py
```

The check copies only package sources and declared notices into a temporary build directory, builds with `--no-index --no-deps --no-build-isolation`, verifies wheel contents byte-for-byte and checks metadata/notices, installs to a temporary target, then checks `python -S -m openrf --help`, the installed console entry point, and actual authenticated HTTP startup and shutdown outside the checkout with a disposable home and database. `-S` disables loading site packages; `PYTHONPATH` points only to the installed target. It does not modify the installed source, operator data or publish a package. GitHub runs this check on its Python 3.11 leg after installing the build dependency explicitly. Build tools are not runtime dependencies.

The wheel includes the same bundled map data, fonts/glyphs, MapLibre assets and vendored QR implementation as the source, and the existing attribution notices. Some historical notices are out of date; before external Python package distribution, review actual bundled third-party licenses and attribution (0L), and complete platform tests. Do not treat the local wheel check as a distribution license audit. Do not publish the wheel to PyPI in this phase.

## Release exclusions

The existing staged ZIP builder now excludes root Python build/dist, `.venv`, egg-info and type/lint caches, and rejects `.gitignore` along with reserved user-managed paths. Still use a clean staging directory, not a live installation. Full Windows-path/collision and artifact validation is a later 0J task.

## Remaining 0J work

- Establish incremental lint and type-check baselines without mass rewriting existing code; make tool installation explicit and versions reproducible.
- Improve release manifest/path and artifact validation; verify source and package version contracts.
- Validate actual Python 3.11/3.14 CI and optional dependency combinations; Linux/ARM64 and Debian builds remain outstanding. Existing 0G/0H caveats remain open.
