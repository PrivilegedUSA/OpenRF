# v0.2.276 — Phase 0C domain extraction exit gates

- 250 exact registrations + 58 full-match patterns = 308 registrations in 17 domain modules. Final 20 exact registrations relocate nine Survival Library HTTP branches: four GET paths and sixteen early POST paths. Original parsing, status/error messages, explicit confirmation, locks and exception semantics are preserved. Underlying reader, reading history, catalog, downloads and local library implementation are unchanged; native Kiwix operation is still unverified.
- Remove 87 call-time imports from `server.py` in route modules, replacing them with imports from the owning modules. Retain call-time resolution to keep test seams mockable and avoid changing initialization behavior. Move the shared weather serial ownership guard to `openrf/serial_access.py`; both manual and scheduled paths use it. Update mock targets to the actual dependencies; no production behavior is intentionally changed.
- Central `server.py` (431 lines) retains HTTP transport, security checks, shared body decoding and error translation, the explicit static asset allowlist, server construction/shutdown, and CLI. No per-domain API path branches remain. The private API remains loopback-only; authentication and CSP are 0G work. No frontend restructuring in this patch.
- Regression gates verify that route modules import independently without loading `openrf.server`, all domain API dispatch resides in the registry, new library paths have the original method/body stage and exact matching, and reader commands retain content-type and confirmation checks. Existing API tests remain in place.

The remainder below records earlier stages, not the current architecture.

# v0.2.274 update — remaining non-Survival-Library API branches

The registry now contains 230 exact method/path pairs and 58 pattern registrations across 16 domain modules. All legacy API branches except Survival Library/Kiwix are routed through the registry. Static asset serving and server lifecycle stay in server.py. Specialized binary imports and routes with endpoint-specific JSON parsing use the early POST stage, keeping original per-handler safeguards. Broad legacy prefix handlers retain their validation and error statuses, including unknown MeshCore/Reticulum actions. Existing test-patching seams via call-time server imports remain for later cleanup. No auth or CSP change; do not expose the private API to LAN or hotspot.

The following text describes earlier migration stages, not the current registry inventory.

# Incremental API route migration (v0.2.273)

The registry now contains 190 exact method/path pairs and 31 full-match patterns across 16 route modules (221 registrations, not a count of every possible dynamic URL). New modules: `surveillance.py`, `hardware.py`, `deletions.py`. `server.py` is 1,297 lines versus 1,857 in v0.2.272 and 2,682 in v0.2.270.

- Exact routes take precedence over patterns within the same method/stage. Patterns are compiled once, matched against the entire parsed path, and evaluated in registration order. No automatic URL decoding, path normalization or method fallback. Some legacy DELETE prefixes accept extra segments; the original ID-validation and response behavior is preserved rather than silently tightened.
- `stage='early'` is restricted to POST routes with their own body handling. It runs after Host/Origin/fetch-metadata gates and before generic JSON decoding. This preserves bodyless camera probe, stop, record and snapshot commands as well as endpoint-specific JSON/error semantics. Normal POST dispatch retains shared body limits and generic exception translation.
- All DELETE routes now dispatch through the registry. DELETE additionally rejects `Sec-Fetch-Site: cross-site`, aligning it with GET and POST; Host and Origin gates remain in place.
- Surveillance stream, thumbnail, recording range responses, consent checks and locks are retained. Hardware/serial/Wi-Fi/BLE route functions use explicit deferred imports from the server to preserve established dependency-injection and mock targets. This is an intermediate dependency seam, not the final architecture; move these seams into dedicated services in a later patch.
- Remaining legacy routes include Kiwix/library, maps and vector assets, special uploads, exports, cellular/mesh management and several navigation/messaging paths. Kiwix code and its outstanding troubleshooting remain unchanged. The private API is not exposed on a LAN; local authentication and CSP work remain planned for 0G.

## Previous migration notes

# Incremental API route migration (v0.2.272)

The stdlib HTTP server remains the transport and security boundary. `openrf/router.py` provides an exact (method, parsed path) registry; `openrf/routes/` holds domain handlers. The registry contains 161 method/path pairs: 85 GET and 76 POST. The second batch adds 136 pairs in 11 domain modules (emergency, navigation, cameras, radio, maps, survey, cellular, mesh, Bluetooth, SDR and network). All existing nonmigrated routes continue through the old dispatcher. There is no new endpoint or new network exposure.

- GET dispatch occurs only after the existing Host, Origin and fetch-metadata checks.
- POST dispatch occurs inside the existing JSON decoding and exception translation block, **after** legacy special upload/probe/reader dispatch. A matched route cannot fall through to a second response. Existing weather payload validation and response handling are preserved, including the historical ordering before the generic JSON-object check. Newly migrated POST routes use `Route.requires_object` to enforce the existing JSON-object requirement before calling the domain handler.
- `Router.json_limit` is the single table for the original JSON byte ceilings. Special binary upload limits are unchanged and remain outside this table.
- Exact matching preserves case and trailing slashes. Query parsing and validation remain in domain handlers. Unsupported methods are not automatically mapped to another method. Unknown routes fall through to the existing response handling. DELETE and regex-based parameterized routing are not migrated yet.
- Domain handlers accept the current request handler and decoded body; only the HTTP entrypoints call dispatch. They do not open listeners or weaken existing guards.
- Weather serial endpoints remain in `server.py` pending extraction of shared hardware ownership/serial query hooks. Routes whose dependencies are patched through the server module in existing tests remain there until the dependency seams are migrated deliberately; special uploads, DELETE and parameterized endpoints are also unchanged. Existing hardware managers are not replaced. No CSP or authentication change in this release; Phase 0G remains required before any public portal.

## Future route migration checklist

1. Inventory original matching precedence, accepted methods, body mode and size, query handling, status/schema, security gates, side effects and locks.
2. Add or retain contract/negative tests for the domain before moving code. Preserve original response paths and exception handling, including downloads and streams.
3. Register exact routes in a domain module. Migrate dynamic paths only after explicit pattern precedence and matching regression tests; do not broaden matching or normalize paths silently.
4. Run targeted and full regression suites; check static assets, launchers, offline resource preservation, ZIP manifest and prior managed files. No runtime dependencies or UI redesign.

This is a foundation, not completion of every endpoint migration. Keep the existing API private on loopback and Kiwix troubleshooting open.
