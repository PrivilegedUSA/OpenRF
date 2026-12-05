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

The check copies only package sources and declared notices into a temporary build directory, builds with `--no-index --no-deps --no-build-isolation`, verifies wheel contents byte-for-byte and checks metadata/notices, installs to a temporary target, then checks `python -S -m openrf --help`, the installed console entry point, and actual authenticated HTTP startup and shutdown outside the checkout with a disposable home and database. `-S` disables loading site packages; `PYTHONPATH` points only to the installed target. It does not modify the installed source, operator data or publish a package. GitHub runs this check on its Python 3.11 leg after installing the pinned developer-only requirements explicitly. Build tools are not runtime dependencies.

The wheel includes the same bundled map data, fonts/glyphs, MapLibre assets and vendored QR implementation as the source, and the existing attribution notices. Some historical notices are out of date; before external Python package distribution, review actual bundled third-party licenses and attribution (0L), and complete platform tests. Do not treat the local wheel check as a distribution license audit. Do not publish the wheel to PyPI in this phase.

## Release exclusions

The existing staged ZIP builder now excludes root Python build/dist, `.venv`, egg-info and type/lint caches, and rejects `.gitignore` along with reserved user-managed paths. Still use a clean staging directory, not a live installation. v0.2.321 adds stronger path/collision and artifact checks, described below.

## Remaining 0J work

- Run the pinned lint/type gates in CI and address any initial diagnostics; gradually extend the rule and typed-module coverage.
- Test Windows updater compatibility with the hardened archive on the actual host; perform broader source inventory and release verification in 0N.
- Validate actual Python 3.11/3.14 CI and optional dependency combinations; Linux/ARM64 and Debian builds remain outstanding. Existing 0G/0H caveats remain open.


## v0.2.321 — incremental quality and release checks

Keep the application stdlib-only at source startup. Developer tools are installed explicitly in an isolated environment, using exact versions in `requirements-dev.txt` (including direct and expected transitive dependencies; not a hash-locked or cross-platform resolved environment). The Python 3.11 CI leg runs the new quality gates and complete archive smoke check. The normal Linux preflight requires no Ruff or mypy installation; it checks version synchronization offline. No Python package upload is added.

```sh
python3 -m venv /tmp/openrf-dev
/tmp/openrf-dev/bin/python -m pip install -r requirements-dev.txt
/tmp/openrf-dev/bin/python tools/check_dev_quality.py
/tmp/openrf-dev/bin/python tools/check_python_package.py
python3 tools/check_release_bundle.py
```

Use Python 3.11 for the reference developer environment. Ruff initially checks E9/F63/F7 classes across first-party Python in `openrf`, `tests`, `tools` (excluding vendored QR code and generated dependency directories), and the broader E9/F rules for `router.py` and `response_security.py`. Mypy strict mode checks those two modules with Python 3.11 semantics. Type annotations and a header-writer protocol do not change route or response behavior. This is not a full-project style or type audit; further rule coverage requires incremental validation. The environment used for v0.2.321 had no Ruff/mypy and DNS blocked their installation; CI has not been observed. Exact pins are proposed, not a verified platform lock.

### Release version synchronization

Change only `openrf/__init__.py`, then run `python3 tools/sync_release_version.py`. It updates the shell's first-party cache keys (including four previously stale keys), visible version, workspace module import cache keys, weather source marker, Electron backend expectation, npm package and root lock metadata, bundle-format example, and generated index. `--check` is read-only and runs in the shared preflight. Historical changelog headings and fixed old-version compatibility fixtures are preserved; current asset URL assertions derive their version from Python. The release-stage manifest is generated from the canonical version by `tools/check_release_bundle.py`. For manual staged builds the root manifest still must match; the builder refuses drift.

### Complete cumulative ZIP checks

`python3 tools/build_release_zip.py --source-root STAGE --output OpenRF-vX.Y.Z.zip` builds a complete release and validates it before atomic replacement. `python3 tools/build_release_zip.py --verify OpenRF-vX.Y.Z.zip` independently checks a complete archive without extracting it (v0.2.321 or newer; older archives may not satisfy the new contract). The CLI and default builder require a release, not just a manifest. Check strict manifest keys/types and duplicate keys, Windows path traversal, control/invalid characters and device names, case-folded path and file/directory collisions, reserved local data and common key/database filenames, symlinks/special entries, compression/entry metadata, CRC, required files, frontend fragment inventory/composition, versioned assets and workspace module imports, Python metadata and Electron versions. The writer disables ZIP64; verifier rejects extended/ZIP64-like entries. The disposable stage check builds twice and compares SHA-256, and verifies again independently. Determinism is within the same toolchain, not across arbitrary zlib versions. The verifier is not a signature or arbitrary-secret detector, and is not a replacement for the Windows updater or OS-specific extraction security. Build only from clean, reviewed source; keep local investigation files outside source.

0J remains underway pending tool execution, real Python 3.11/3.14 CI and target checks. Optional dependencies, ARM64, Debian builds and third-party redistribution notices remain open; no 0K work in this patch.


## v0.2.322 Debian installer validation

The native packaging launcher continues to use the pinned npm lockfile and local shared preflight. It now calls the Debian verifier with `--source-root`, which compares every managed `openrf/` file, startup script and original/third-party notice against the reviewed source using SHA-256 (canonical Python version checked directly). It rejects unexpected app payload files, duplicate paths, special entries, unsafe paths, managed-resource symlinks, absent link targets and common private data artifacts. It inspects the ELF header for little-endian 64-bit x86-64 (amd64) or AArch64 (arm64) and requires executable permissions. This verifies headers and content, not native execution or all Chromium libraries. Only review trusted build outputs; this is not a general-purpose hostile archive sandbox, a signature check, or a maintainer-script audit. No extraction or installation is done by the verifier.

The Electron build configuration now copies current attribution documents and existing data-license text files, in addition to LICENSE/COPYRIGHT and the vendored QR license. Electron/Chromium upstream notice files are required in the output. The bundled map, glyphs and JS/CSS are retained; precise asset provenance, license texts, corresponding source/ODbL obligations and redistribution terms remain open. Do not infer permission to distribute an installer from passing this check.

Local build (network and npm/Electron build tools required):

```sh
bash tools/build-openrf-deb.sh amd64
bash tools/build-openrf-deb.sh arm64
```

The existing PowerShell wrapper also remains available. A GitHub Actions manual dispatch with `build_deb` selected adds separate amd64 and arm64 build-and-inspect jobs after the normal test matrix. Normal pushes do not run these jobs; no installers are published or uploaded automatically. ARM64 cross-building on a hosted x86-64 runner does not establish Raspberry Pi runtime compatibility. Electron download/build success, package layout compatibility with the actual builder and installed GUI startup/upgrade remain unverified.

Actual Ruff/mypy diagnostics are not yet available. Keep their initial narrow baseline unchanged until those tools can run; do not expand strict scope on guesswork. No 0K implementation starts here. See the release validation record for exact results.

## v0.2.323 — first observed CI lint diagnostic

GitHub Actions run #241 (v0.2.322, Python 3.11) reached the pinned quality launcher but Ruff rejected `match = Mock(); match.group.return_value = '1'` in `tests/test_http_drain_v309.py`. This is valid Python; the diagnostic is consistent with a soft-keyword parser issue. Split the statements and rename the mock, preserving the original regression assertions. No lint suppression, dependency upgrade, or scope reduction. The first lint command failed before the strict module lint and mypy commands could run. Full CI confirmation remains pending.

## Closure of planned implementation

On December 5, 2026 the user confirmed v0.2.323 GitHub checks passed after the Ruff correction. 0J planned tooling is complete on that evidence (not independently inspected logs); actual native Debian build/installation, ARM64, optional dependency combinations and redistribution compliance remain outstanding. Phase 0K starts in v0.2.324.
