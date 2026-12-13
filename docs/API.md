# Local HTTP API developer guide

OpenRF's private, same-origin HTTP interface is for the local field console and its own clients. It is not a stable public SDK, remote administration interface or hotspot API. The [generated route inventory](API_ROUTES.md) lists declared paths, method, handler and dispatch mode. For actual request/response fields, follow the handler source, frontend caller and relevant regression fixture; the inventory deliberately does not invent an OpenAPI schema or promise that hardware is available.

## Safe local inspection

Launch the application normally and use the port you selected. These read-only examples use the health probe and metadata/optional-feature summaries, not a live scan or mutation. Curl prompts for the local password when `-u openrf` is supplied.

```sh
curl --fail http://127.0.0.1:8765/api/health
curl --fail -u openrf http://127.0.0.1:8765/api/meta
curl --fail -u openrf http://127.0.0.1:8765/api/device/features
```

For developer tooling, the Basic username is `openrf`; use the current per-launch token in the private runtime credential file. Normal browser users sign in with the reusable owner password at `/login` when configured; their session cookie authenticates private requests. See [device security](DEVICE_SECURITY_PLAN.md). Never include tokens in URLs, logs or examples. A Bearer authorization header is also supported. Health returns `status` and `version`. Meta reports release/platform/mode and scan state. Optional feature status describes initialization, not physical readiness. See [security](PHASE_0G_SECURITY.md) for Host/Origin/Fetch Metadata restrictions and the native reader caveat. A 401 means missing/invalid credentials; 403 can mean wrong origin, Host or embedding restrictions. Do not disable authentication or expose the private server to debug a client.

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

### Local radio path terrain (6A–6E)

Authenticated `POST /api/field-toolkit/radio-terrain-profile` accepts `start`, `end` (longitude, latitude pairs) and integer `sample_count` (2–501), optionally `line_of_sight` with `start_height_m`, `end_height_m` (0–1000 m above ground) and `earth_model` (`geometric` or `standard_refraction`). An optional `fresnel` object within `line_of_sight` accepts exactly `frequency_mhz` (0.1–100000). It returns a separate `fresnel` summary and per-sample first-zone radii, lower 60% target boundaries and margins (null when unknown). LOS and Fresnel modes require at least three samples. Unknown keys are rejected. Path length 1 m–500 km; local HGT only; no persistence or online activity. Missing samples are null; optional sampled clearance results do not predict signal strength. With `fresnel`, an optional `line_of_sight.link_budget` object accepts exactly seven numeric inputs: `tx_power_dbm` (−100 to 100), `tx_gain_dbi` and `rx_gain_dbi` (−50 to 80 each), `tx_loss_db` and `rx_loss_db` (0–100 each), `extra_loss_db` (0–200), `sensitivity_dbm` (−200 to 0). Returns a separate `link_budget` summary: entered assumptions, free-space reference, EIRP, modeled receive power and margin, optional dominant sampled single-edge scenario with status and null values when unavailable. Reference remains separate from terrain; no actual RF measurements. See [Radio Propagation](RADIO_PROPAGATION.md).

The same authenticated endpoint accepts an explicit top-level `coverage: true` in addition to the full link-budget profile request. Start is the transmitter and End sets only the radius (1–50 km); `sample_count` is limited to 3–101. The response `kind: modeled_coverage_samples` includes 36 discrete receiver points (three rings, twelve bearings), counts by modeled sensitivity status, model inputs, and null margins when the single-edge scenario is unavailable. No interpolation, persistence or network activity; terrain lock and existing authentication remain in effect. No change to the previous request shape.

### Personal vault (9D)

`GET /api/vault` reads status only. `POST /api/vault` requires `confirmed: true` and one action: `create`, `unlock`, `lock`, `list`, `read`, `add`, `update`, `delete`. All except lock require the passphrase in the bounded JSON body (768 KiB). Content actions require an active verification session and reauthentication; read/update/delete require an opaque record `id`; add/update require `kind`, `title`, `content` (UTF-8 text or canonical base64 for documents). Lists omit bodies; read returns only the selected record. Authentication cannot be disabled for these routes; no query parameters; responses are no-store. Additional actions: `backup` (unlocked; returns authenticated ciphertext as base64), `restore` (missing vault only; requires canonical base64 `backup` and original passphrase), `rotate` (unlocked; requires `new_passphrase`). All require explicit confirmation and lock afterward. Restore validates the full authenticated schema and never overwrites. No forgotten-passphrase reset or secure deletion. Experimental disposable data only. See [vault design](PERSONAL_VAULT.md).

## Satellite readiness (v0.3.58)

Private `GET /api/satellite/readiness` accepts no query parameters. Explicit passive Linux USB-serial metadata and planned capability registry only; no provider or hardware connection. See [Phase 10](SATELLITE_DIGITAL_RADIO.md).

Private `POST /api/satellite/predict` accepts `line1`, `line2`, `source`, `at_utc` (UTC seconds). Local modeled SGP4 result only; 503 if optional engine missing, 400 on invalid elements or epoch window. No persistence or external calls.

Private `POST /api/satellite/passes` accepts the same four fields plus `latitude_deg`, `longitude_deg`, `altitude_m`, `hours` (1–24 integer), `minimum_elevation_deg` (0–90). Returns a modeled-only 30-second sampled geometric schedule with first/peak/last qualifying samples and boundary flags; 503 if engine missing or busy, 400 on invalid inputs or propagation. No alerts, persistence or external access. See [satellite guide](SATELLITE_DIGITAL_RADIO.md).

Private `POST /api/satellite/digital-preview` accepts only `text` (1–4096 ASCII characters, 1–20 nonempty JSON lines, 1024 characters per trimmed line) and `authorized: true`. Historical rtl_433 weather output only. Returns model label, line number, Celsius temperature and relative humidity (null when absent), and generic per-line rejection reasons. Drops device IDs, raw fields and source timestamps; no RF verification, execution, storage or alerts. Readiness also reports boolean `rtl_433_on_path`, not a verified decoder. See [Phase 10 guide](SATELLITE_DIGITAL_RADIO.md).

Private `POST /api/satellite/text-preview` accepts `profile: rockblock_sbd_9602_9603`, `direction: outbound|inbound`, `value` (test text or complete hex frame), `test_only: true` only. Offline UTF-8 codec with 340/270 directional payload byte limits; no serial, provider, queue, transmission or delivery verification. See [Phase 10 guide](SATELLITE_DIGITAL_RADIO.md).

Private `GET /api/satellite/outbox` lists up to 64 unencrypted local drafts. Private POST on the same path accepts `local_only_confirmed: true` and either `action: queue`, `profile: rockblock_sbd_9602_9603`, `text` (340 UTF-8 bytes maximum), or `action: cancel|delete`, `id` (positive integer). Delete requires cancellation. No query parameters, automatic send, service, recipient or delivery override. Both return a local-only report with `queued_not_sent` / `canceled_not_sent` and `delivery_verified: false`. No-store is not encryption at rest. See [Phase 10 guide](SATELLITE_DIGITAL_RADIO.md).

Private `POST /api/satellite/checkin-preview` accepts exact fields `source: manual`, `location_confirmed: true`, `latitude`, `longitude` (finite numeric degrees), or `source: gpsd`, `location_confirmed: true` only. Returns an unsaved candidate SBD plain-text draft and byte count, explicit source and `prepared_not_sent` with false persistence/transmission/provider/delivery/SOS flags. GPS source uses a one-time local gpsd read and requires fresh timestamp and reported accuracy. No query parameters; no automatic queue or transmission. See [Phase 10 guide](SATELLITE_DIGITAL_RADIO.md).

Private `POST /api/satellite/gateway-review` accepts only `review_confirmed: true` with no query parameters. Returns up to 20 newest eligible signature-validated incoming LXMF text candidates (no attachments, valid sender address/time, fits 340-byte profile) from the existing local manager snapshot; opt-in LXMF history may synchronize as usual. No satellite outbox write, provider contact, forwarding, verified Pocket identity or delivery. Explicit frontend copy into an empty draft and separate existing outbox consent are required to save. See [Phase 10 guide](SATELLITE_DIGITAL_RADIO.md).

Private `POST /api/satellite/cost-preview` takes exactly `assumptions_confirmed: true`, `fixed_cents`, `attempt_cents`, `planned_attempts`, `extra_attempts`, `budget_cents` (nonnegative integers; money capped at 100,000,000 USD cents per input, counts at 10,000 each). No query parameters. Returns an offline integer-cent scenario and signed budget difference. No persistence, transport, provider quote, send authorization or enforced spending limit.


Private `GET /api/device/profile` returns a nullable local installation profile and software capability scope. `POST /api/device/profile` accepts exactly `action` (`create` or `edit`), `confirmed: true`, `name` (1–48 ASCII letters, digits, spaces, hyphens or underscores; no surrounding spaces; at least one alphanumeric), `role` (`field`, `base`, `relay`, `development`). No query parameters. Server-generated UUIDv4 is stable across edits; it is not a credential. No discovery, peer pairing, hardware verification, network requests or sharing. Database clones copy the UUID.

Private `GET /api/device/peers` lists the nullable local exchange card and up to 32 saved unverified claims. `POST /api/device/peers` accepts exactly `action: enroll`, `confirmed: true`, `card` (JSON string, max 1024 characters), or `action: remove`, `confirmed: true`, `installation_id` (canonical UUIDv4). Cards must have exactly `kind: OPENRF_DEVICE_CARD`, `schema_version: 1`, `installation_id`, `name`, `role`; profile name/role rules apply. No query parameters. Requires a local profile to enroll; rejects duplicate/self IDs, duplicate card fields and unknown fields. No trust, permissions, discovery or peer transport. All routes remain private.

Private `POST /api/device/peer-text` accepts exactly `action: prepare`, `confirmed: true`, `peer_id`, `key` (64 lowercase hexadecimal characters representing a random 32-byte pair key), and `text`; or `action: verify` with `envelope` replacing `text`. Local profile and enrolled other ID are required. Returns a bounded plaintext HMAC envelope or a key-verified preview, not a trust, delivery or replay decision. No saved content or network operations. Use disposable data only; keep keys private and the local API loopback-only.


Private `POST /api/device/peer-journal`: `action: list`, `confirmed: true` lists at most 20 local non-imported journal titles and revisions. `action: prepare` additionally requires `peer_id`, `key`, `source_id` and `revision`; `action: preview` or `import` requires `peer_id`, `key`, `envelope` instead. Only a selected bounded plaintext title/note/category is exchanged. Import independently authenticates the envelope and creates a new local entry plus durable duplicate ledger, with no overwrite or automatic transfer. See [Device Ecosystem](DEVICE_ECOSYSTEM.md). Keep API loopback-only; use test data.

Private `POST /api/device/peer-sensor`: explicit `confirmed: true` with `action: list` (latest 20 eligible saved weather samples with selection digests) or `archive` (up to 128 historical peer reports); `prepare` also requires `peer_id`, `key`, `source_id` and `digest`; `preview` or `import` instead requires `peer_id`, `key`, `envelope`. Manual plaintext HMAC exchange only; import stores separate historical reports, never local weather readings or alerts. See [Device Ecosystem](DEVICE_ECOSYSTEM.md).


### Universal remote profiles (12F)

Private `GET /api/hardware/remote-profiles` returns six fixed planning templates and at most 64 local unpaired profiles. Private POST (4 KiB) requires `confirm: true` and exactly `action: create`, `name`, `driver_key`, `notes`; for `action: update` additionally require current integer `id` and `revision`; for `action: delete` require only `action`, `confirm`, `id`, `revision`. No query parameters, pairing, commands or transport. Responses explicitly deny control authorization; SQLite storage is unencrypted.

Private `GET /api/hardware/remote-layouts` returns current profile identities and inert display layouts, with separate layout revisions (0 for unsaved defaults). Private POST (4 KiB) requires `confirm: true`, `action: save` or `reset`, current integer `id`, `revision` and `layout_revision`; save additionally requires `buttons`, a complete unique permutation of template actions with only `action`, plain `label` (1–32 characters), and Boolean `visible`. Reset accepts no buttons. No query parameters or command execution. Layout save/reset does not change pairing or control authorization. Profile edits/deletion remove layouts.

Private GET `/api/hardware/ir-remote` lists current IR profiles and learned binding metadata (not wire codes). POST same path (4 KiB) accepts exactly `confirm:true`, `operation`, `id`, `revision`, `action`; learn adds `port`, send adds `port` and current `token`, forget adds `token`. No query parameters. Only standard NEC consumer buttons on saved IR profiles; no raw command injection or automatic retry. See [hardware expansion](HARDWARE_EXPANSION.md).

Private GET `/api/hardware/subghz-enrollment` lists local, unverified enrollment receipts; POST (4 KiB) supports explicit `record` or `forget` only. See [Phase 12H](HARDWARE_EXPANSION.md). No RF action, pairing command or access-control device support.

Private GET `/api/hardware/garage-status` lists garage/gate profiles; POST (4 KiB) accepts exactly `confirm:true`, `id`, `revision`, `port` for one read-only status snapshot. No query parameters, motion or pairing commands.

Private GET `/api/hardware/wireless-remote` lists local wireless profiles. POST (4 KiB) accepts exactly `confirm:true`, `id`, `revision`, `port`, `operation` (`status`, `on`, `off`), `hardware_id`, `device_id`, `transport` (`wifi`, `ble`) for one configured consumer-lamp bridge operation. No arbitrary network endpoints, retries, discovery or pairing. See [hardware guide](HARDWARE_EXPANSION.md).

Private GET `/api/hardware/smart-home` lists smart-home profiles. POST (4 KiB) uses the same exact fields as wireless-remote, but requires a smart-home profile and transport `zigbee`, `zwave`, `matter` or `home_assistant`. Candidate USB lamp bridge only; no native protocol or gateway API client.

### Private saved-record metadata search

`POST /api/device/record-search` accepts an authenticated JSON object with `query` (2–120 characters, at most 12 words) and `scope` (`journal`, `investigations`, `observations`, or `all`). No URL query, 4 KiB request ceiling. Response contains bounded `results` (`scope`, `page`, `id`, `title`, `detail`, `timestamp`), `limited_scopes`, `more_matches` and `scan_limit`. This read-only endpoint does not index body text, identifiers, coordinates or other private stores. Results are not live measurements; source/status labels are preserved. The local UI submits only by explicit user action; responses are not cached. See [platform plan](PLATFORM_IMPROVEMENTS.md).

## Storage inventory (Phase 15G)

Authenticated `GET /api/device/storage-inventory` takes no query parameters and returns bounded logical-size category and filesystem summaries without paths or filenames. Authenticated `POST /api/device/storage-cleanup` accepts only `{"action":"preview"}` or `{"action":"apply","review":"<review digest>","confirm":true}` (4 KiB maximum). The digest identifies the reviewed bounded candidate set; it is not an authentication credential. Apply recomputes the candidate set and rejects mismatches. Only eligible derived FCC overview JSON files in the existing cache folders may be removed. Do not automatically retry a cleanup request or assume cancellation of the client stops a running server operation. See [platform plan](PLATFORM_IMPROVEMENTS.md) and [release checks](RELEASE_0.3.120_TESTS.md).


Authenticated `GET /api/device/field-readiness` accepts no query parameters. Explicit read-only inventory, schema version 1, 14 fixed rows with reported/attention/unknown states. No private record content, paths, coordinates, or manual-check timestamps; no GPS, RF action, acquisition, or remote HTTP. The existing strict loopback router status probe is the sole HTTP request made by the backend. No readiness certification; see [platform plan](PLATFORM_IMPROVEMENTS.md).

### Private supply inventory (16E)

Authenticated GET/POST `/api/field/supplies` accepts no query parameters. GET returns up to 1,000 records, categories, server-local date and seven-day reminder window. POST requires `confirmed: true` and exact fields: `action: create` plus `name`, `category`, `quantity` (finite 0–1e9), `unit`, `expiration`, `maintenance` (ISO date or empty/null), `notes`; `update` adds integer `id` and `revision`; `delete` requires only `action`, `confirmed`, `id`, `revision`; `check_reminders` requires only `action`, `confirmed`. Mutations are transactional. Reminder checks produce private local inbox notices (source `supply_inventory`), with duplicate suppression by item/date/type and no automatic eviction. Optional scheduled checks are enabled separately via `/api/field/schedule`. See [Field Toolkit](FIELD_TOOLKIT.md).

### Private trip plans (16F)

Authenticated GET/POST `/api/field/trip-plans`, no query parameters. GET returns up to 100 plans, UTC server snapshot, derived overdue flags and local monitor status. POST requires exact fields and `confirmed: true`: `create` with `name`, `destination`, `route`, `contact`, `departure`, `expected_return`, `interval_minutes`, `grace_minutes`; `update` adds `id` and `revision` and is draft-only; `arm`, `complete`, `cancel`, `delete` require `id` and `revision`; `checkin` also requires `location` (operator-reported text, possibly empty). UTC offset required for dates; return must follow departure within 365 days. No remote delivery; worker creates private `trip_plan` notices only for armed plans. See [Field Toolkit](FIELD_TOOLKIT.md).


### Experimental NOAA Weather Radio sample (16G)

`POST /api/weather/same/analyze` (private loopback only) accepts exactly `id` (current completed NOAA-channel NFM capture), `counties` (array of 1–31 unique six-digit strings), `confirmed` (true). Capture and audio use the existing radio endpoints. Analysis is bounded and may create a private inbox notice only for a recent, matched, in-window non-test header with at least two distinct identical bursts and no conflicting decoded header. Does not accept raw header strings or arbitrary audio. Returns candidate headers with source, event code, geographic codes, issue/purge UTC, repeat count, match and notice state; no live monitoring, authenticity guarantee or remote delivery. See [NOAA Radio guide](NOAA_WEATHER_RADIO.md).

### Private field schedule (16H)

Authenticated GET/POST `/api/field/schedule`, no query parameters. GET returns up to 500 entries, server UTC snapshot, inventory settings and monitor status. POST requires `confirmed: true` and exact fields: `create` with `title`, `kind` (event/task/alarm/birthday/anniversary/rotation), `start` (ISO date/time with explicit offset, 2000–2099), `repeat` (none/daily/weekly/yearly), `notify` (boolean); `update` adds `id`, `revision` and cannot edit a timer or completed task. `delete`, `complete` (task only), `disarm` require `id`, `revision`. `timer` requires title and integer `seconds` (1–604800). `import` accepts 1–100 objects with title/start/repeat, saved unarmed. `inventory` requires boolean `enabled`. Worker writes private `field_schedule` inbox notices and advances due marker atomically. No remote delivery; repeats are fixed UTC, and inventory checks use server local dates. See [Field Toolkit](FIELD_TOOLKIT.md).

### Emergency Medical ID

Authenticated GET/POST `/api/field/medical-id` with no query parameters. GET returns `revision`, `enabled`, and `fields`. POST requires exact `action`, integer `revision`, and `confirmed: true`; `save` additionally requires boolean `enabled` and a bounded `fields` object (allowed keys name, birth_year, allergies, medications, conditions, contact, other). `disable` retains fields, `delete` clears them; stale revisions are rejected. Authenticated GET `/api/field/medical-id/print` returns an inert printable HTML document if fields exist. Separately, exact GET `/medical-id` returns the selected document only when explicitly enabled, with loopback host and same-origin request checks, no embedding, and no-store. No public JSON endpoint or guest listener registration. See [Field Toolkit](FIELD_TOOLKIT.md) for privacy boundaries.

## Drone Remote ID sample (experimental)

Authenticated `POST /api/ble/scan` with exactly `{"remote_id":true}` requests a bounded aircraft-only sample rather than a normal survey receipt. No client-provided measurements are accepted. See [Remote ID guide](DRONE_REMOTE_ID.md) for limitations.
