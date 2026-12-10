# Dependency and redistribution inventory

Reviewed against the source declarations for v0.2.332. This is a classification of what the project declares or ships, not a complete transitive SBOM, vulnerability audit, compatibility matrix or legal clearance. Do not install every optional package by default.

## Runtime and build dependencies

| Component | Source of truth | Role |
|---|---|---|
| Python 3.11+ / standard library (including SQLite) | [pyproject.toml](../pyproject.toml) | Core runtime; no required third-party Python packages |
| Optional Python extras | [pyproject.toml](../pyproject.toml) | Install only required integration, in the active interpreter |
| Ruff, mypy, setuptools, pip and their declared supporting packages | [requirements-dev.txt](../requirements-dev.txt) | Exact development reference versions; not runtime requirements |
| Playwright, coverage and declared supporting packages | [requirements-browser.txt](../requirements-browser.txt) | Python 3.11 CI browser/coverage tools; not runtime requirements |
| Node 22 in CI | [workflow](../.github/workflows/openrf-linux.yml) | JavaScript tests; no Node requirement for Python source runtime |
| Electron 45.4.1, electron-builder 26.18.1 | [package.json](../tools/openrf-electron/package.json), [lockfile](../tools/openrf-electron/package-lock.json) | Optional native desktop shell and installer; lockfile records npm graph, Linux package dependencies in package.json |

### Declared optional Python extras

| Extra | Packages |
|---|---|
| meshtastic | meshtastic, PyPubSub |
| meshcore | meshcore |
| reticulum | rns, lxmf |
| serial | pyserial |
| radio-bluetooth | benlink |
| encrypted-backup | cryptography |
| personal-vault | cryptography (experimental encrypted vault; disposable data only pending recovery and review) |
| coverage-compiler | pyshp, pyproj, shapely |
| packaging | build>=1.2, setuptools>=77 |

Optional runtime versions are not locked or fully matrix-tested. For a native installation check interpreter, architecture, package availability and the feature-specific setup guide before installing. Record resolved versions and licenses for any distribution. Python 3.14/ARM64 wheels and optional package combinations remain unverified as a complete matrix.

## Separately installed native services and tools

Examples, not a comprehensive executable allowlist: NetworkManager (`nmcli`), BlueZ, RTL-SDR (`rtl_fm` and SDR tools), `rtl_433`, camera/media tools, Valhalla, Kiwix, Kolibri and Ollama. Availability depends on distribution packages, permissions, supported hardware and feature configuration; these are not guaranteed by core startup. Use the [feature inventory](FEATURE_INVENTORY.md) and individual setup guides. Do not publish native programs, models, archives or firmware from a local installation as part of the source ZIP. Model/content terms may differ from the serving software's license.

## Shipped third-party materials and outstanding review

| Material | Evidence in tree | Follow-up before redistribution |
|---|---|---|
| Original OpenRF source | [LICENSE](../LICENSE), [COPYRIGHT](../COPYRIGHT) | GPL-3.0-or-later; preserve notices and corresponding source requirements |
| MapLibre GL JS 4.7.1 JS/CSS | [vendor directory](../openrf/static/vendor/), [map notices](OPENRF_MAP_STYLE_NOTICES.md) | Verify exact upstream notice/license text and distribution provenance; separate optional 5.24.0 cache not the bundled version |
| Regional OSM-derived MBTiles and local styles | [resources](../openrf/resources/), [map notices](OPENRF_MAP_STYLE_NOTICES.md) | Verify source snapshot, build recipe, attribution and applicable ODbL/data obligations |
| Noto glyph PBF ranges | [fonts directory](../openrf/resources/fonts/) | Verify exact glyph provenance, applicable license text and hosting/redistribution terms |
| Trip-state boundaries | [builder](../tools/build_trip_state_boundaries.py), [retained license texts](licenses/) | Verify original dataset/version, modifications and notice requirements |
| Street-name data | [resource](../openrf/resources/street_names.json) | Verify dataset provenance and distribution terms; do not infer coverage or ownership |
| Font Awesome SVGs | [third-party notices](THIRD_PARTY.md) | Preserve CC BY attribution and review each shipped icon |
| Vendored python-qrcode 8.2 matrix encoder | [README](../openrf/vendor_qrcode/README.md), [LICENSE](../openrf/vendor_qrcode/LICENSE) | Retain upstream BSD license and modification notes |
| Optional Electron/Chromium installer payload | [packaging guide](PHASE_0J_PACKAGING.md) | Actual builder output, upstream notices, transitive native libraries and corresponding source requirements still need review |
| Archived Android project and firmware examples | [legacy](../legacy/README.md), [firmware](../firmware/) | Preserve archive notices; inventory Android libraries and firmware dependencies independently before redistribution |

Existing [third-party notices](THIRD_PARTY.md) and [map notices](OPENRF_MAP_STYLE_NOTICES.md) remain packaged. Historical notes may describe earlier versions. This review does not grant rights or assert complete compliance. The source bundle preserves existing assets and does not add new third-party content. Before publishing any distributable, establish a version-specific list of actually shipped files, exact upstream releases/hashes and notices, review data and model terms, obtain missing notices and satisfy applicable source obligations. Keep unresolved items visible in Phase 0J/0N; do not interpret a passing ZIP/deb verifier as a licensing clearance.
