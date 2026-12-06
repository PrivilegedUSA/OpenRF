# Current Linux architecture

Source overview reviewed against v0.2.330 for Phase 0L. The [historical architecture notes](ARCHITECTURE_HISTORY.md) preserve older implementation decisions verbatim; older version-specific statements are not current contracts.

```text
Browser / optional Electron shell
  |  authenticated HTTP/JSON + static assets (IPv4 loopback)
  v
openrf/server.py — HTTP boundary, dispatch, lifecycle
  |-- router.py + routes/ — exact/full-match route registry and domain handlers
  |-- local_auth.py + response_security.py — private access and response policy
  |-- optional_features.py — startup service registry / dependency ownership
  |-- storage.py — local SQLite repository
  |-- domain managers — map, navigation, hardware, radio, mesh, weather,
  |                     surveillance, emergency, survival library, etc.
  `-- optional native programs / hardware adapters / local data stores
```

## Backend boundaries

- `openrf/__main__.py` invokes `server.main()`. `server.create_server` binds `127.0.0.1`, uses default authentication and constructs the service registry. The server boundary handles request security and limits before dispatch, including specialized upload routes. `router.py` and `routes/` hold routing and domain handlers; see [route migration](ROUTE_MIGRATION.md).
- Domain logic and persistent storage remain separate from HTTP handlers where practical. `storage.py` owns the core observation/session repository; feature modules may own other SQLite databases, files and worker lifecycles. Read the owning module before changing a schema or recovery behavior. Never copy live databases into a release.
- Optional modules are startup-only; their disable allowlist and dependency states are described in [optional features](PHASE_0I_OPTIONAL_FEATURES.md). UI presence does not imply a connected driver. Use explicit capability and failure states rather than invented measurements.
- Local auth and response policies are described in [security](PHASE_0G_SECURITY.md). Keep native reader/guest sharing boundaries distinct from the private API. Native Kiwix isolation remains unresolved; use the documented disabling policy when appropriate. See [resource audit](PHASE_0H_RESOURCE_AUDIT.md) for thread/connection ownership and remaining warnings.

## Frontend boundaries

- `tools/frontend_html/order.json` defines ordered shell/page fragments. Edit those sources, not just the generated `openrf/static/index.html`; run `python3 tools/build_frontend_html.py` and `--check` after changes. `tools/sync_release_version.py` updates release identifiers and generated HTML from `openrf/__init__.py`.
- `openrf/static/frontend-core.js` provides shared transport, formatting, preference and application-state helpers. `app.js` coordinates startup and compatibility with existing feature scripts. Native `.mjs` workspaces extract functionality without replacing the existing DOM/event contract. Since v0.2.347, `event-bindings.mjs` is an explicit re-export facade over nine `events-*.mjs` feature modules. Registration remains at the original `app.js` call sites; evaluation is inert. The classic compatibility bridge still publishes the same names. Edit event bodies in the owning module; update explicit exports, asset registration and contract tests when changing the module graph. Classic feature scripts retain private scope and namespace interfaces. See [frontend migration](FRONTEND_MIGRATION.md) and [state ownership](PHASE_0F_STATE_OWNERSHIP.md).
- MapLibre vector rendering and raster/grid fallback are separate paths. The bundled regional data is not a nationwide offline archive. Keep source attribution and local/offline behavior explicit. No-WebGL and real offline vector rendering are covered by browser tests.
- State is not a blanket persistence schema. Preserve explicit local/session preference boundaries, tab lifecycle, timer cleanup and private data separation.

## Release and validation boundaries

Use the [documentation index](README.md) for setup and feature-specific guides. [Packaging](PHASE_0J_PACKAGING.md) explains source, wheel and Debian paths; [browser/coverage](PHASE_0K_BROWSER_COVERAGE.md) describes CI gates. The operator confirmed v0.2.330 CI passed; this is not native Electron, ARM64, Kiwix or hardware validation. New changes require fresh tests. Existing Android code stays in [legacy](../legacy/README.md), not the active build.
