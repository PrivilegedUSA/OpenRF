# Local HTTP API developer guide

OpenRF's private, same-origin HTTP interface is for the local field console and its own clients. It is not a stable public SDK, remote administration interface or hotspot API. The [generated route inventory](API_ROUTES.md) lists declared paths, method, handler and dispatch mode. For actual request/response fields, follow the handler source, frontend caller and relevant regression fixture; the inventory deliberately does not invent an OpenAPI schema or promise that hardware is available.

## Safe local inspection

Launch the application normally and use the port you selected. These read-only examples use the health probe and metadata/optional-feature summaries, not a live scan or mutation. Curl prompts for the local password when `-u openrf` is supplied.

```sh
curl --fail http://127.0.0.1:8765/api/health
curl --fail -u openrf http://127.0.0.1:8765/api/meta
curl --fail -u openrf http://127.0.0.1:8765/api/device/features
```

The username is `openrf`; use the current per-launch token from the console's password-file path. Never include tokens in URLs, logs or examples. A Bearer authorization header is also supported. Health returns `status` and `version`. Meta reports release/platform/mode and scan state. Optional feature status describes initialization, not physical readiness. See [security](PHASE_0G_SECURITY.md) for Host/Origin/Fetch Metadata restrictions and the native reader caveat. A 401 means missing/invalid credentials; 403 can mean wrong origin, Host or embedding restrictions. Do not disable authentication or expose the private server to debug a client.

## Routing contract

- [server.py](../openrf/server.py) handles HTTP access, response policy, body decoding and shared GET, DELETE, early and normal POST error translation; [router.py](../openrf/router.py) handles exact/full-match routes and per-path JSON limits. Exact paths win over patterns within a dispatch stage. Query handling belongs to the domain handler. Unsupported paths fail closed; there is no automatic method fallback.
- Normal POSTs use `application/json`, a nonzero Content-Length and a default 16 KiB limit, with explicit overrides in `JSON_LIMITS`. Some routes require an object. Early POST handlers own body parsing and may accept binary uploads or perform special checks. Do not generalize one handler's body limits to other routes.
- Successful responses may be JSON, media, CSV, binary downloads or streams. Error responses vary by boundary (including the plain-text 401 challenge). Explicit `RequestValidationError` failures and request decoding errors can return 400, conflicts 409, and unhandled unexpected faults 500 with generic text. Use application-authored messages, never raw exception details, in explicit validation exceptions. A response already started is closed rather than replaced with a second error. Legacy domain handlers still have some local error mappings; domain services may return other documented statuses including 503 when unavailable. See the [0P-D audit](RELEASE_0.2.345_TESTS.md). Read the handler rather than assuming all errors have one schema.
- A registered route is not evidence of a connected radio, current measurements or safe idempotency. Review side effects even for GETs. Never automatically retry mutation, transmission, import, restore or start/stop requests. Use explicit operator consent and authorized equipment.

## Changes and tests

Add or modify a route in its owning module, preserve authentication and response helpers, matching order, limits, status codes and existing clients. Add positive and negative tests with disposable repositories and mocked native/hardware boundaries; include malformed bodies, unauthorized requests, unavailable services and concurrency as applicable. Use `python3 tools/check_api_inventory.py --write` after registry changes and review the generated diff. The shared preflight checks the inventory for drift. This is a static documentation check only, not a runtime API compatibility test. See [route migration](ROUTE_MIGRATION.md), [architecture](ARCHITECTURE.md) and [contributing](../CONTRIBUTING.md).

## Field Toolkit context (v0.3.1)

`GET /api/navigation/gnss` also accepts the explicit `X-OpenRF-GNSS-Consent: field-toolkit` header for a one-shot local gpsd read. Authentication and same-origin restrictions remain in force; no query parameters are accepted. `POST /api/field-toolkit/terrain` accepts only numeric `latitude` and `longitude` in geographic bounds. It samples installed HGT terrain under the terrain operation lock and returns `local_terrain` or `unavailable`, nullable `elevation_m`, tile name and provenance flags. No online lookup or persistent query record; no raw location in the URL. See [Field Toolkit](FIELD_TOOLKIT.md).

## Field Journal (v0.3.8)

See the [private journal API and storage contract](FIELD_JOURNAL.md). All fifteen endpoints require existing administrative authentication.

### Network Toolkit (Phase 3A)

`GET /api/network/inventory` returns a passive Linux namespace snapshot (no query options; authenticated, no-store). See [Network Toolkit](NETWORK_TOOLKIT.md) for fields and limitations.

`POST /api/network/wireless-channels` runs one authorized aggregate scan or optional driver counter delta. See [Network Toolkit](NETWORK_TOOLKIT.md).

`POST /api/network/diagnostic` runs one explicitly authorized bounded ping, IPv4 gateway or system resolver diagnostic. See [Network Toolkit](NETWORK_TOOLKIT.md) for fields, consent and limitations.

### Network Toolkit history (Phase 3D)

`POST /api/network/inventory` explicitly saves a fresh passive snapshot; existing diagnostic and wireless POSTs accept optional boolean `save_history`. `GET /api/network/history` lists private saved reports, and `POST /api/network/history/remove` deletes explicitly confirmed selections. See the [Network Toolkit history contract](NETWORK_TOOLKIT.md) for bounds, filters, consent, comparisons and privacy. No background probes.

### Local radio path terrain (6A)

Authenticated `POST /api/field-toolkit/radio-terrain-profile` accepts exactly `start`, `end` (longitude, latitude pairs) and integer `sample_count` (2–501). Path length 1 m–500 km; local HGT only; no persistence or online activity. Missing samples are null; no clearance or signal prediction. See [Radio Propagation](RADIO_PROPAGATION.md).
