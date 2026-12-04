# Phase 0F — State and event ownership audit (v0.2.296)

The shared application state factory introduced in v0.2.294 now supplies 118 fields, including eight former cross-workspace bindings and 14 additional initial defaults. The preference readers still run in their original startup positions. Do not persist the whole state object: it contains live maps, timers, GPS-derived information, and other private session state. Native document/window events retain their existing synchronous dispatch and payloads. This is a source inventory, not proof of browser execution.

## Browser storage

All 30 explicit first-party storage read/write call sites (15 reads and 15 writes) now use `OpenRFCore.preferences`. The API accepts the browser object and explicit `local` or `session` scope. It does not catch or change storage failures; each feature retains its original fallback policy and schema validation. Reload detection is centralized. Missing storage remains optional, and no new keys, writes, data formats, network calls or automatic GPS collection were introduced.

| Owner | Existing stored data | Scope |
|---|---|---|
| Application shell | Selected page (reload only), basemap, vector source, map layer visibility | Session / local |
| Navigation | Address search choice, route preferences, saved road avoidances, camera approach preferences | Local |
| Workspace tabs | Selected tab and active-tab scroll offset | Session |
| Browser workspace | Tabs and bookmarks (not browser session contents) | Local |
| Cellular map | Carrier, coverage kind and profile selection | Local |
| Mesh / MeshCore / Reticulum | Unread counters and backend receive sequence (not messages) | Session |

Existing road avoidance coordinates and browser addresses are still stored as before; the API must not be used to persist arbitrary observations, private message contents, or authentication material. This patch does not implement encryption at rest or authentication.

## Migrated cross-workspace mutable bindings

| Field(s) in shared state | Intended owner | Direct consumers |
|---|---|---|
| `navigationOpen`, `activeMapTool` | Application shell | Shell, map/destination/road planning, event bindings |
| `observationLocationRequestId`, `observationLocationFix` | Manual observation dialog | Shell and event bindings; preserve cancellation and stale-fix checks |
| `topoPollTimer` | Offline area workspace | Offline map job polling; preserve timer cleanup |
| `navAddressCache`, `addressProviderInfo`, `navAddressTimer` | Destination search | Destination preview, destination map, search and event bindings; preserve explicit online preference and debounce |

All eight bindings are now properties on the existing shared state, not separate lexical bindings. Camera alert Sets, navigation travel mode and other deterministic defaults also moved into the factory. The factory creates fresh collections per instance. The application shell still reads two persisted preferences at their original startup positions. Feature-private IIFE state remains private; there is no new persistence or event abstraction. The native-module regression exercises shared dialog cancellation, stale callback rejection, topo timer cleanup and address provider/cache ownership. The existing event registration and page lifecycle suites preserve dispatch order. Real browser lifecycle validation remains open with 0E/0K. No 0G work started.

## Literal event publisher/listener inventory

This inventory is based on literal event names in first-party `dispatchEvent(new Event/CustomEvent(...))` and `addEventListener(...)` calls. The shared `pageLifecycleEvents` function constructs its event names dynamically, so page lifecycle publishers are listed as shared lifecycle where applicable. It does not capture other dynamic calls or prove registration order.

| Event | Literal publisher(s), or shared lifecycle | Literal listener(s) |
|---|---|---|
| `openrf:breadcrumbs-state` | field-breadcrumbs.js | event-bindings.mjs |
| `openrf:browser-hidden` | Shared page lifecycle | browser-workspace.js |
| `openrf:browser-shown` | Shared page lifecycle | browser-workspace.js |
| `openrf:checkin-map-requested` | emergency-checkins.js | event-bindings.mjs |
| `openrf:checkins-cleared` | No literal publisher located | emergency-checkins.js |
| `openrf:connections-changed` | mesh_connections.js | mesh.js, reticulum.js |
| `openrf:emergency-shown` | emergency-checkins.js, emergency-inbox.js, emergency-protocol.js, emergency-sos.js | emergency-backup.js, emergency-checkins.js, emergency-dashboard.js, emergency-handoff.js, emergency-inbox.js, emergency-library.js, emergency-protocol.js, emergency-sos.js, emergency-survival.js, emergency-teams.js, emergency.js, survival-library.js |
| `openrf:ham-copy-frequency` | chirp-import.js, ham-bluetooth.js, ham-cat.js | ham-operating.js, ham-tabs.js |
| `openrf:ham-inventory` | ham-transceiver.js | ham-audio.js, ham-live.js |
| `openrf:ham-tab` | ham-tabs.js | ham-aprs.js, ham-live.js, ham-scan.js |
| `openrf:hardware-shown` | Shared page lifecycle | field_hotspot.js, mesh_connections.js, wifi_halow.js |
| `openrf:map-shown` | Shared page lifecycle | mesh-dashboard.js |
| `openrf:mesh-network-shown` | Shared page lifecycle | mesh-dashboard.js |
| `openrf:mesh-node-conversation` | mesh-dashboard.js | mesh.js, meshcore.js, reticulum.js |
| `openrf:meshcore-shown` | Shared page lifecycle | meshcore.js |
| `openrf:meshcore-unread` | meshcore.js | mesh.js |
| `openrf:messages-shown` | Shared page lifecycle | mesh.js |
| `openrf:outbox-changed` | emergency-protocol.js, emergency-teams.js | emergency-handoff.js |
| `openrf:radio-shown` | Shared page lifecycle | radio.js |
| `openrf:reticulum-shown` | Shared page lifecycle | reticulum.js |
| `openrf:reticulum-unread` | reticulum.js | mesh.js, reticulum-tabs.js |
| `openrf:sdr-sites-changed` | spectrum.js | event-bindings.mjs, sdr-history.js |
| `openrf:settings-shown` | Shared page lifecycle | app-settings.js |
| `openrf:spectrum-shown` | Shared page lifecycle | spectrum.js |
| `openrf:surveillance-hidden` | Shared page lifecycle | surveillance.js |
| `openrf:surveillance-shown` | Shared page lifecycle | surveillance.js |
| `openrf:survival-source-open` | survival-ai.js | survival-library.js, survival-tabs.js |
| `openrf:trips-shown` | Shared page lifecycle | saved-trips.js |
| `openrf:weather-hidden` | Shared page lifecycle | weather.js |
| `openrf:weather-shown` | Shared page lifecycle | weather.js |

The `openrf:emergency-shown` event is also emitted by emergency operations as a refresh notification; do not coalesce it with page activation or suppress repeated dispatch. Retain existing CustomEvent payloads and document/window targets.
