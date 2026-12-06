# Changelog archive — part 02

60 original entries (v0.2.195–v0.2.271). Original order retained, including repeated version headings from merged branches. [Current changelog](../../CHANGELOG.md).

## v0.2.271 — Phase 0B / 0C: Route registry and initial domain extraction

- Introduce an exact-method/path route registry with duplicate registration checks and a read-only route mapping.
- Centralize the existing JSON request ceilings without changing limits.
- Extract 21 weather and four health/device-readiness method/path pairs into domain route modules. Existing GET security gates and POST JSON decoding/error translation remain in place. Unmigrated endpoints use their original dispatch paths.
- Preserve weather serial hardware hooks, parameterized routes, streaming/upload handlers, camera concurrency fix and Kiwix code for later migrations. No new authentication or CSP changes; private API stays loopback-only.
- Add six routing/security regression tests and document the incremental architecture.

## v0.2.270 — Phase 0A: Architecture and stability baseline

- Fix camera probe concurrency: release the diagnostic slot before sending the completed HTTP response; still reject concurrent diagnostics with 429. Preserve existing successful and missing-camera response formats.
- Add deterministic lock-at-response and overlapping-request regression tests.
- Record Phase 0 incremental architecture, security and release gates; pause expansion after Field Toolkit 1A.
- Preserve bundled offline map, existing feature UI, settings and Kiwix implementation. Native Kiwix troubleshooting remains open.

## v0.2.269 — Expansion Phase 1A: Field Toolkit

- Add an offline Field Toolkit workspace with Radio, Power, Navigation and Outdoors tabs.
- Include 14 calculators and reference tools: antenna, frequency/wavelength, link budget, RF power, battery, solar, Ohm’s law, two coordinate conversions, distance/bearing, manual slope, approximate sunrise/sunset, moon phase and bearing conversion.
- No hardware compass, live GPS or terrain integration; no network requests or persisted input values.
- Preserve the Survival Library/Kiwix code and settings; existing native-reader issue remains unresolved pending user testing.


<!-- Shared earlier history -->

## v0.2.268 — Survival Library Phase 5

- Search the currently selected ZIM using the local Kiwix HTTP search endpoint; show article links and native search fallback.
- Save article bookmarks and archive favorites to private SQLite, tied to original storage and archive identity. Open them after restart; clear or disable the local recent-opening history independently.
- Preserve article navigation during reader status polling. Do not inspect the isolated reader frame or claim to track in-frame navigation.
- No cross-archive search, full-text support on archives without an index, or live Kiwix verification in this build environment.

## v0.2.267 — Survival Library Phase 4 and built-in handbook

- Add explicit single-worker Kiwix archive downloads, persistent progress, pause/resume/cancel, restart recovery, free-space and storage identity checks, SHA-256 verification, no-overwrite publication and indexing.
- Flag possible newer dated editions without deleting older files.
- Ship twelve compact, searchable offline survival topics as application HTML, independent of Kiwix and storage setup.
- Live Kiwix downloads and physical device behavior remain unverified.

## v0.2.266 — Survival Library Phase 3

- Add explicit background Kiwix OPDS catalog refresh and durable last-good snapshot.
- Browse titles, descriptions, language, publisher categories and size limits offline. Show local filename/size matches without claiming integrity verification.
- No archive downloads or automatic network requests; native reader and local inventory retained.

## v0.2.265 — Survival Library Phase 2

- Add optional native Kiwix reader with explicit start/stop, indexed archive validation, loopback-only binding, separate browser origin, process health and cleanup.
- Create a default local library folder on request; retain custom storage and existing references.
- No automatic package installation, catalog download or network sharing. See docs/SURVIVAL_LIBRARY.md.

## v0.2.264 — Survival Library Phase 1

- Add Emergency → Survival Library with dedicated storage selection, disk space and optional Kiwix executable detection.
- Index local ZIM/PDF/EPUB/HTML/text filenames in a separate private SQLite database, with search, pagination, explicit bounded scans and missing/changed-storage status. No network downloads or file-content serving.
- Keep existing Plans & References, starter packs, radio, mapping and coverage behavior. See docs/SURVIVAL_LIBRARY.md.

## v0.2.263 — Sidebar navigation order

- Move Web Browser directly below Saved as the final scrollable workspace link.
- Preserve App Settings in the existing fixed sidebar footer and all other navigation ordering and behavior.

## v0.2.262 — CI and radio asset serving fixes

- Allowlist the existing Hamlib CAT and Bluetooth radio scripts so the browser can load them.
- Test the actual versioned emergency and breadcrumb script URLs instead of historical cache keys.
- Synchronize the weather script version marker and add a release consistency guard.
- Retain v0.2.261 tab styling, scroll behavior and radio hardware safety model; no coverage compiler or transmit changes.

## v0.2.261 — Radio hardware integration preparation and consistent tabs

- Add host-tested C++ reference PTT safety state model, hardware integration plan and physical validation gates; no production firmware, physical wiring or app TX path.
- Share Emergency tab styling with Weather Station and Surveillance. All five workspaces reset document scroll on a different tab; restore the selected tab and its saved scroll on refresh.
- Add hardware validation readiness card and regression tests. Existing coverage compiler unchanged.

## v0.2.260 — Ham Radio Phase 7B

- Add opt-in Benlink BLE channel readback for an explicitly selected, OS-paired authorized radio. No writes to radio settings, PTT, audio, GPS or beaconing.
- Copy compatible CAT/BLE reported RX frequency into an unsaved receive-only VFO plan. HF readback is retained but outside the current VFO range.
- Fix Ham Radio checkbox alignment, action rows, form spacing, stored-channel width, and microphone meter styling.
- See docs/HAM_BLUETOOTH.md for limitations and setup.

## v0.2.259 — Ham Radio Phase 7A

- Add explicit loopback Hamlib CAT snapshots (frequency, mode, passband and reported PTT).
- Add passive Bluetooth controller, BlueZ and optional Benlink readiness; no pairing or radio control.
- Preserve transmit lockout and all prior radio features. See docs/HAM_CAT.md.

## v0.2.258 — Ham Radio Phase 6B

- Add a private SQLite-backed APRS draft and own-station comment (manual-only reporting plan, disabled; no coordinates, outgoing queue or send).
- Add an explicitly selected own/authorized station position snapshot to the vector and raster map, including provenance and receipt/import time. No automatic location updates, tracks, saved coordinates or internet service; clear or hide it at any time.
- Preserve receive-only KISS, history and all existing radio/coverage features. No actual packet TX or physical testing.

## v0.2.257 — Ham Radio Phase 6A

- Add shared-style APRS tab, bounded receive-only loopback KISS TCP listener, AX.25 UI/TNC2 decoding, message filter, and historical text import.
- Decode simple messages, acknowledgement/rejection IDs, status and unambiguous uncompressed positions. No RF verification, map tracks, disk history, auto-ACK, beacon, internet connection or RF transmission.
- Add tests and docs/HAM_APRS.md. Existing coverage/compiler and radio features unchanged.

## v0.2.256 — Ham Radio Phase 5B and shared tabs

- Match Emergency, Hardware and Ham Radio tab styling; remove Emergency tab icons, use background-only inactive hover and active border.
- Organize Ham Radio into Console, Scan, Audio, Interfaces and Channel Lists without replacing existing controls.
- Add explicit saved VFO receive and bounded RTL-SDR memory scan with dwell, priority-first ordering, exclusions, optional audio-RMS hold and cancellation. No RF signal strength or transmitter claim.
- Preserve coverage compiler and database formats. Hardware tuning validation remains outstanding.

## 0.2.255 — Ham radio operating console (Phase 5A)

- Add local VFO planning with integer-Hz frequency entry/steps, simplex/repeater/receive-only modes, calculated TX, squelch, bandwidth, independent CTCSS/DCS and polarity fields.
- Persist editable named memories and manual included-channel stepping in the existing private SQLite database; preserve CHIRP imports and provide explicit RX-frequency-only handoff to VFO/RTL-SDR.
- No radio tuning, live scan, audio changes or transmit enablement. Coverage tools unchanged. See docs/HAM_OPERATING.md.

## 0.2.254 — Native ham radio bench driver

- Added SA818S VHF/UHF variant profiles and bounded UART handshake/receive-configuration CLI (dry run by default).
- Extended passive USB serial inventory and native radio guidance. No native audio or PTT; actual RF remains unverified.
- Added isolated bench documentation and regression tests.

## v0.2.253

- Ham phase 3B bench foundation: local-only AIOC CM108 GPIO pulse and separate bounded PCM playback tools, explicit endpoint identity, dry-run default, interactive physical isolation confirmation, bounded pulse and best-effort release. No browser hardware PTT or RF transmission. No serial opening or automatic radio pairing.
- Add isolated bench panel and validation checklist; independent hardware cutoff, real microphone-to-radio streaming, DigiRig PTT and physical tests remain pending. Existing live RX and CHIRP unchanged; no coverage/compiler changes.

## v0.2.252

- Ham phase 3A: explicit USB live receive session with bounded PCM ring, browser playback, token-scoped polling, six-second inactivity lease, five-minute maximum session, USB identity rechecks, stall detection and mutual exclusion with short samples.
- Add browser-local microphone level check and clearly labeled hold-to-talk rehearsal, with cancellation, navigation cleanup and simulated timeout. No physical PTT, transmit audio or radio tuning. Phase 3B requires bench hardware validation.
- Retain existing CHIRP profiles, RTL-SDR clips, coverage compiler and data formats. No new mandatory Python dependencies.

## v0.2.251

- Ham radio phase 2: explicit USB capture input selection for AIOC descriptor matches and manually confirmed DigiRig-style generic audio candidates. Connection identity and PCM endpoint are rechecked before and after each bounded capture; changed inputs and incomplete audio fail closed.
- Add 5/10/15-second ALSA receive-only tests with browser playback, stop/discard and status. Samples are held in server memory only, not saved automatically. Requires separately installed alsa-utils and Linux-visible hardware. No serial/HID open, PTT, tuning, transmit audio or live streaming.
- Preserve CHIRP, RTL-SDR, coverage compiler and existing databases. Physical hardware validation is pending; see docs/AMATEUR_RADIO_ROADMAP.md.

## v0.2.250

- Ham radio phase 1: passive driver registry and local USB/ALSA/serial/HID inventory with AIOC descriptor matching and generic DigiRig component candidates. No device opens, live audio, tuning or PTT. Native radio and Hamlib profiles are planned only.
- Add Ham Radio interface selector and readiness panel; preserve CHIRP import and RTL-SDR receive clips. Add fixture, API and frontend regression tests. No coverage compiler or database changes.

## v0.2.249

- Phase 10: cache exact preaggregated overview grids by power-of-two scale, profile and source fingerprint, in RAM and on disk. Preserve prior grid results, polygon budgets, provider report density semantics and detailed H3 geometry.
- Cap disposable disk cache writes per directory (default 256 MiB; configurable), reject malformed cache entries, invalidate on source identity changes, and expose read-only storage inspection, selective prewarming and explicit cache trimming via a local CLI. Never delete source packs, compiler staging or unrelated files.
- No compiler or pack schema changes. Cold cache generation still needs source SQLite queries; physical Raspberry Pi benchmarks and nationwide acceptance testing remain pending. See docs/COVERAGE_DOWNLOADS.md.

## v0.2.248

- Phase 9: single-file signed coverage catalogs using OpenSSL SHA-256 signatures and an independently pinned public key. Reject tampering, missing keys and unsigned downgrade when pinned; local drafts and labeled legacy unsigned catalogs remain compatible.
- Add signing and public HTTPS endpoint audit commands: first/last byte ranges and optional streaming full wire checksum. Preserve objects-first R2 publication and approval gate. No production key or endpoint provisioned; no actual publication or live R2 testing.
- Correct stale weather JavaScript version marker exposed by the full v0.2.247 regression suite. Compiler and database schema unchanged. See docs/COVERAGE_DISTRIBUTION.md.

## v0.2.247

- Persist coverage transfer queues atomically on the coverage drive, including completed states and pinned artifact metadata. Restore interrupted jobs as paused, requiring explicit resume; reject changed catalog offers or source URLs. Cancel a queue without deleting installed packs or reusable partial data.
- Add a queue detail list, update-all eligible installed states, and conservative additional-space estimates. Report disconnected coverage symlinks instead of internal-drive free space. Retain per-artifact disk checks and verified installation/rollback.
- No per-carrier replacement (state packs contain multiple profiles), public catalog publication, compiler or rendering changes. No automatic network request after a restart. Interrupted database/marker replacement still needs manual recovery. See docs/COVERAGE_DOWNLOADS.md.

## v0.2.246

- Prepare immutable gzip distribution artifacts from active standalone FCC packs; no recompilation.
- Add gzip transfer resume, wire and installed SHA-256 validation, bounded unpacking, and storage checks. Raw catalogs remain supported.
- Explicit approval gate, dry-run-first R2 uploader (objects first, catalog last), and explicit trusted HTTPS catalog fetch. No public data uploaded.
- Separate installed and compressed download sizes in the coverage manager.
- Compiler and renderer unchanged. See docs/COVERAGE_DISTRIBUTION.md.

## v0.2.245

- Phase 5: prune FCC packs outside the viewport only after indexed R-tree probes verify a conservative geographic envelope. Cache active pack metadata and verified extents by file identity, refreshing on activation, replacement or removal. Explicit reload refreshes metadata; unexpected geographic data falls back to the existing query path.
- Load selected reference/coverage layers progressively in serial requests, publish completed carriers, report progress and reject stale partial results. Keep the original per-carrier budget, profile selection, polygon colors and grid density semantics. Bound the in-memory overview cache; stream grid aggregation instead of retaining all source state grids.
- No source pack rebuild, format change, compiler change or network dependency. Cold national overview generation and single-carrier queries can still take time; state-by-state streaming and full-size Raspberry Pi/WSL benchmarks remain future work.

## v0.2.244

- Phase 4: use current planned road/walking route geometry to suggest offline cellular state packs locally, from Directions and Trips & Maps. Generalized buffered state outlines, segment intersection (not endpoint-only), editable selections handed to existing verified downloader, installed/missing/review status and known download sizes.
- No automatic downloads, no route persistence or external route lookup. No compiler, renderer, transfer or database schema changes. Public distribution catalog still required. Boundary data are approximate and may include nearby states; review manually.

## v0.2.243

- Add installed state inventory with storage and revision comparison, explicit removal of active standalone packs without legacy originals, and separately confirmed verified updates from an authorized published catalog. Preserve existing profiles; backup and rollback on replacement failure; interrupted maintenance requires review.
- Disable updates/removal while a local compiler or known compiler workspace is active. No changes to the nationwide compiler, renderer or database schema. Legacy originals, FCC archives and overview caches remain untouched. No public catalog configured; trip integration remains future work.

## v0.2.242

- Add published-catalog coverage transfer engine and UI: sequential missing-state downloads, pause/resume and retry, immutable hash-addressed raw SQLite artifacts, byte progress, SHA-256 and compact schema/integrity checks, no-clobber installation and standalone activation.
- Local compiler drafts remain read-only; no default public source or authorization claimed. Existing active/inactive/original packs are never replaced. Partial bytes persist across restarts; reselect to resume. Updates/removal, compressed transport, remote catalog discovery and trip selection remain future work.
- No compiler algorithm or renderer changes.

## v0.2.241

- Add read-only Offline coverage downloads panel under Map layers → Cellular infrastructure & coverage: individual state, Census region and nationwide selection; active/inactive/original pack inventory, date comparison, known installed and transport sizes, and available drive space.
- Read the adjacent nationwide compiler distribution draft or a locally configured catalog without modifying the compilation workspace. Drafts are not public downloads; unknown sizes are not guessed. No actual downloads, updates, removal, trip-based selection or publication in this release. No renderer or database format changes.

## v0.2.240

- Normalize legacy FCC date-specific viewport selectors on the server as well as the browser, preserving explicit manual import selections. Report selected state pack sources in viewport status for diagnostics. No renderer or coverage pack changes.

## v0.2.239

- Group FCC coverage selections by carrier, technology and reception environment across installed states rather than by a single revision date. Show the installed revision range in the dropdown, preserve source dates, migrate saved FCC selections, and retain date-specific manual imports and legacy API selectors.
- Default FCC view includes matching active state packs, including different revisions of the same filing. No map styling, geometry, cache format, database migration or compilation changes.

## v0.2.238

- Nationwide FCC H3 plan/run/status CLI for 50 states and DC, provider selection, credentialed catalog adapter and local archive mode. Sequential downloads with byte progress, temporary-failure retries, strong-ETag range resume where supported, and ZIP/member/schema validation.
- Persistent plan and state journal, direct compact compilation, existing state pack protection, optional standalone activation and a local draft distribution manifest with SHA-256 and installed sizes. Resume completed archives and states; interrupted state compilation restarts that state.
- FCC API adapter requires live account verification; no FCC credentials or datasets bundled, no redistribution approval, no upload or in-app downloader. Existing coverage renderer unchanged.

## v0.2.237

- Explicit standalone activation for validated compact v2 FCC state packs, including discovery without original v1 databases and portability to a clean installation. Original-linked activation still checks freshness; standalone pins a specific file stamp and must be reactivated after moving or replacing the file. No automatic removal of original packs.
- Direct build from H3 shapefile/GeoPackage ZIPs into the shared compact state format, skipping v1 intermediates. Initial direct path is for new states or isolated output folders only; no overwriting existing state data. Provider-specific inputs preferred; aggregate-only states supported. All selected input groups must share a filing and vintage.
- Activation stage messages and status command. Existing compact geometry, map renderer, overview cache, colors, and viewport behavior are unchanged. Nationwide acquisition, manifests/hosting, replacement lifecycle and Pi performance are future work.

## v0.2.236

- Restore the exact v0.2.233 cellular coverage rendering and overview implementation at user request, including ordinary overlapping translucent solid carrier colors, prior polygon budget, overview grid and cache behavior. Retain the v0.2.233 viewport retry and disconnect fixes. No changes to original or compact FCC packs, activation, preferences or storage configuration. The approximate overview and occasional coarse grid at intermediate zoom levels are known limitations.
- Supersedes the experimental rendering changes in v0.2.234 and v0.2.235; the experiment-specific test is not applicable to the restored renderer.

## v0.2.235

- Restore the v0.2.233 solid-color cellular rendering path after v0.2.234 visibility regression; remove experimental stripe patterns and dynamic paint changes. Retain density-based overview opacity and transparent outlines. Show rendering errors in the cellular status instead of silently logging them.
- Restore earlier viewport budget and reusable overview-v1 cache to reduce cold-start work. No compact pack rebuild, activation change, source downloads or cache deletion required. Multi-carrier comparison and finer gap-preserving overviews remain future work.
- Test actual bundled MapLibre style validation, layer selection, source updates and style recreation. Live California visual verification is still required.

## v0.2.234

- Retain original FCC polygons within a higher bounded viewport budget; finer adaptive overview grid with approximate H3 area-density shading and no overview outlines. Sparse bins no longer receive a fixed minimum fill. New disposable overview-v2 cache; original and compact databases unchanged.
- Show separate diagonal carrier color bands when multiple carrier layers are visible, on vector and raster maps. Bands are a visual encoding, not a sub-cell measurement or an additional coverage claim. Preserve per-carrier profiles and colors.
- Actual California rendering speed, appearance and statewide accuracy remain local acceptance checks; this is not exact polygon union or precomputed tile generation.

## v0.2.233

- Serialize cellular viewport loads per tab, coalesce queued zoom/pan changes, retain previous viewport during transient failure, retry twice and allow explicit reload. Reject stale responses. Handle client disconnects without sending a second HTTP error. Existing compact and original coverage packs unchanged.

## v0.2.232

- Add optional compact shared state FCC packs using integer H3 IDs and lossless delta-coded polygon coordinates; deduplicate identical cell/geometry pairs across carriers. Preserve original databases and verify every geometry round trip and membership count before publishing. Explicit activation, deactivation and fallback when originals change. No H3 geometry reconstruction or new runtime dependencies.
- Accept FCC H3 GeoPackage ZIP inputs (optional Shapely/pyproj), including renamed `geo.zip` files; retain shapefile support, choose source format explicitly, and record original archive member names. Raw propagation coverage is not supported.
- Real California optimization, GeoPackage schema validation and performance measurements remain local acceptance steps. Nationwide downloads and standalone distribution packs are not implemented.

## v0.2.231

- Remove carrier-name underlines; use a subtle teal hover and expanded-state highlight, a pointer cursor and existing keyboard focus feedback. Respect reduced-motion preferences. Checkbox and carrier information behavior are unchanged. No database changes.
- Document verified-copy migration of compiled FCC packs to external storage under WSL.

## v0.2.230

- Keep AT&T, T-Mobile, Verizon and Any provider in the main coverage grid. Carrier names open an offline information panel independently of their checkboxes, with selected network-brand examples and service caveats. Move independent regional carrier packs under Advanced, preserving their preference and import support. Use pale lemon for aggregate coverage in both renderers and the legend. No coverage database format changes, rebuilds or downloads.

## v0.2.229

- Keep FCC compiled coverage visible at state and nationwide views using a bounded, cached density overview; detailed H3 polygons remain at local zoom. Explicitly label coarse report cells as not full-cell service. Independent carrier profiles, original state packs and all other data preserved. First overview is prepared locally and may take longer. No new external download.

## v0.2.228

- Recognize provider-specific FCC H3 ZIP filenames and split 5G speed tiers; derive missing provider identity from the six-digit archive identifier, keep unknown providers separate from named carriers, validate conflicting row IDs and speed tiers. Accept partial source sets with independent state/provider packs and protect previously installed profiles from accidental removal. Add a separate statewide aggregate coverage toggle for unattributed statewide sources. Provider-scoped scan/build skips unrelated corrupt statewide files. No actual provider archives tested; synthetic schema fixtures passed.

## v0.2.227

- Add local FCC H3 ZIP coverage compiler with state discovery, measured row progress, source metadata, compressed shared geometry and R-tree queries. Atomic state pack publication; map reads offline packs directly without GIS dependencies. Preserve existing manual packs and all other databases. See docs/FCC_COVERAGE_COMPILER.md. Actual full California source files not available for validation; no hosted nationwide download yet.

## v0.2.226

- Separate RF (light amber), ALPR (saturated orange), public towers (rose) and saved cellular observations (slate) in both renderers and legends. Move Cellular observations into the cellular section without changing its persisted key.
- Show explicit missing carrier coverage data and viewport polygon counts. Add local GeoJSON coverage pack import form with actual transfer progress, validation, atomic cache replacement and per-carrier profile selection. Raw FCC GIS files still require conversion; no automated coverage download or live measurements. Existing tower, camera, mesh and coverage data retained.

## v0.2.225

- Fix likely mid-download ArcGIS HTTP 404 caused by long GET query strings: use form POST, short GET compatibility fallback, and bounded smaller batches when gateway rejects a request. Preserve atomic replacement and show failed record counts and whether an earlier snapshot exists.
- No cellular schema, map styling or other cache changes. Live provider verification pending.

## v0.2.224

- Add an independent offline public cellular reference catalog: FCC ULS/HIFLD tower snapshot from a documented public ArcGIS layer, server-side refresh, record-count progress, previous snapshot retained on incomplete response, viewport limits, selectable details and Snap to location. Public records are not proof of active towers or consumer-carrier ownership.
- Add local OpenCellID CSV/GZIP logical-cell estimate imports (US MCCs) and FCC modeled coverage GeoJSON regional packs with carrier/date/technology/environment provenance, independent toggles and vector/raster rendering. Offline imports require manually acquired source files; no credentials or GIS datasets bundled. Automatic OpenCellID and FCC coverage downloads deferred.
- No existing camera or mesh database migration. See docs/CELLULAR_REFERENCE.md for source caveats, attribution and commands.

## v0.2.223

- Use C/M/R on public mesh markers; preserve network initials on clusters with a compact upper-right count badge (99+ for larger counts; full count in details). Mixed-network overlap badges retain their separate letters and show the total count.
- Replace plus suffixes with existing rounded-square infrastructure marker shapes and role details, including local mesh markers. Preserve borderless 19 px ordinary markers, exact reported coordinates, and existing Snap to location behavior.
- No data, cache, provider, or schema changes. Cellular map development is deferred.

## v0.2.222

- Remove visible mesh marker outlines, retain bright colors and compact overlap badges. Match marker and cluster sizes across networks.
- Add Snap to location for public mesh nodes (each listed node in a cluster), local mesh details, cameras, survey observations and vector waypoints/SDR sites. Preserve actual coordinates and pause navigation camera following without changing the route.

## v0.2.221

- Replace public mesh marker repulsion and leader lines with compact anchored overlap badges and separate network detail sections.
- Bright cyan MeshCore, lime Meshtastic and hot pink Reticulum markers and matching local/public layer keys. No provider, cache or schema changes.

## v0.2.220

- Cluster public mesh nodes by network on both raster and vector renderers. Separate colliding display markers with small pixel offsets and leader lines; keep reported coordinates and cache data unchanged.
- Maintain independent layer toggles, colors and detail panels. No provider, schema or cache changes.

## v0.2.219

- Add public Reticulum directory from REPMAP `/data` with independent offline cache, purple markers, transport filter and source attribution. Only operator-published positions; no IP or name-derived estimates, local announcements or messages. Seven-day cache expiry. Live download not verified; provider data redistribution terms not established; no dataset bundled.
- Retry transient traffic download errors up to two times (2/4 second default delay, honor Retry-After up to 30 seconds; longer waits deferred). Keep cached source records and separate warnings from successful saved counts.

## v0.2.218

- Supplement the US OSM traffic snapshot with separate Chicago official speed and red-light feeds; retain each previous cache on source failure and report partial success. Published locations are not proof of active operation; source records can overlap. No agency data bundled.

- Add public Meshtastic map directory using MeshMap.net `nodes.json`, separate from existing MeshCore and local radio records. Manual refresh only, atomic offline snapshot, 7-day cache expiry; source positions are approximate and not verified reachability. No message, telemetry, neighbor or MQTT topic history saved.
- Move nationwide camera progress bars below their respective status counts, match teal styling, hide when no longer running.
- Public mesh map groups combine enabled networks on both map renderers; green Meshtastic pins and source-labeled details.
- MeshMap.net endpoint and schema reviewed against upstream documentation; live transfer not verified in development environment. Provider source code AGPL-3.0; no upstream code or dataset bundled. Public dataset redistribution terms not established.

## OpenRF v0.2.217 — Nationwide camera databases

One optional update starts independent ALPR and speed/red-light snapshot jobs. Traffic data from [SpeedCams.world](https://speedcams.world/download/united-states), © OpenStreetMap contributors ([ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)), saved in separate local SQLite tables. Counts and provider errors displayed separately; regional Overpass import remains under Advanced. Nationwide describes geographic scope, not completeness or verified operation. Traffic provider live connectivity unverified; mobile reports excluded. No personal data transmitted, no private reports or existing cache deleted.

## OpenRF v0.2.216 — Separate traffic-camera downloads

Regional map imports request speed and red-light cameras only; nationwide ALPR download remains independent. Both actions share one Camera locations section. Single dividers separate map-layer sections. Existing data and preferences retained.

# v0.2.215 — Compact camera controls and regional retry

- Move Camera locations immediately below regional import; shorten buttons and collapse download details.
- Retry transient regional gateway/timeouts as four smaller sequential queries, with all-or-nothing saving and truthful section/byte status.
- Filter camera map requests by selected categories before the result limit; retain the old unfiltered API for other callers.
- No schema changes or cache deletion. See `docs/releases/200-299/RELEASE_0.2.215_TESTS.md`.

# v0.2.214 — Basemap overlay restoration and independent camera import jobs

- Recreated the requested recovery release from the known-good v0.2.212 bundle; the previous undeliverable v0.2.214 archive was unavailable.
- Use full MapLibre style reloads and reattach camera, observation and mesh overlays, preserving preferences and saved data.
- Run regional camera imports as server-owned jobs with reload-safe status, measured byte progress when available, phase labels and provider fallback details. Reduce enforcement relation geometry downloads by requesting explicit device nodes.
- Add national ALPR download progress and saving phase; retain transactional replacement and existing cache. No database migrations or new dependencies.
- See `docs/releases/200-299/RELEASE_0.2.214_TESTS.md` for checks and remaining acceptance steps.

# v0.2.212 — Map import feedback and compact markers

- Regional camera import moved below the layer grid, with separate persistent feedback, busy state and per-type counts. Improve provider failure diagnostics and read timeout.
- Restore Cellular label and shrink individual mesh pins to 16px, clusters to 20px minimum, keeping 10px text.
- Preserve all saved layer preferences and existing cache. See `docs/releases/200-299/RELEASE_0.2.212_TESTS.md`.

# v0.2.211 — Map layer persistence and regional enforcement camera import

- Persist local and public mesh visibility, including restored local refresh when entering Map.
- Reduce mesh pins to 20px and cluster minimum size to 24px; preserve 10px labels and camera palette.
- Extend bounded, explicit OSM camera import to speed and red-light devices; keep community provenance, existing nationwide ALPR cache and private reports.
- Clarify cellular observation label. Public tower, carrier coverage and additional public mesh providers remain planned.
- See `docs/releases/200-299/RELEASE_0.2.211_TESTS.md`.

# v0.2.210 — Camera palette correction

- Red-light cameras red; speed cameras yellow; ALPR/Flock remains orange. Synchronize both renderers, layer swatches and camera keys. Preserve v0.2.209 map styling and cached data.
- See `docs/releases/200-299/RELEASE_0.2.210_TESTS.md`.

# v0.2.209 — Map visual consistency

- Compact, borderless public and local mesh pins, with numeric clusters and rounded-square infrastructure markers. MeshCore blue-teal, Meshtastic green and Reticulum purple; public and local MeshCore labels preserve provenance.
- ALPR/Flock orange, red-light cameras yellow and speed cameras red, consistently on the vector and raster maps, route camera keys and layer swatches.
- Map-scoped borderless buttons and panel shells; retain checkbox outlines, keyboard focus and meaningful navigation/DEMO accents. Consistent drawn close icons and a pinned public directory details header.
- Existing data, camera and mesh directory behavior, navigation and other workspaces are preserved. See `docs/releases/200-299/RELEASE_0.2.209_TESTS.md`.

# v0.2.208 — Public MeshCore record parsing and terminal progress

- Read advertised `adv_lat` / `adv_lon` decimal-degree positions; retain compatibility with older `lat` / `lon` fixtures, reject invalid or missing advertised positions, and report rejected record counts on total validation failure.
- Stop and hide the animated progress bar on failure; retain the error and permit explicit retry.
- Mock FFmpeg discovery in two surveillance unit tests so runners without optional media tools exercise the intended code paths. Runtime surveillance code unchanged.
- See `docs/releases/200-299/RELEASE_0.2.208_TESTS.md`.

# v0.2.207 — Public directory download reliability

- Stream directory transfers with byte-based progress, processing and saving stages. Increase read timeout and response cap; retain cached data on errors.
- Shorter retry delay after ordinary failures; preserve provider throttling.
- See `docs/releases/200-299/RELEASE_0.2.207_TESTS.md`.

# v0.2.206 — Public MeshCore directory foundation

- Add manual public MeshCore snapshot download, bounded offline cache, source-labelled public layers and screen-space map clustering.
- Preserve separate local radio inventory, history and messaging. No automatic external requests; public snapshots can be cleared.
- See `docs/releases/200-299/RELEASE_0.2.206_TESTS.md` for provider limitations and acceptance steps.

# v0.2.205 — Map layer and feature-info fixes

- Give Mesh nodes heading more breathing room and prevent long labels from shrinking checkboxes.
- Display located/unlocated counts, disconnected or unavailable inventories and refresh errors in Map layers; retain the last successful snapshot on transient request failure. No automatic radio connection or coordinate inference.
- Dismiss primary-map feature popups when another map surface or workspace opens or layer settings change. Remove disabled camera markers immediately and invalidate outstanding camera inventory requests.
- See `docs/releases/200-299/RELEASE_0.2.205_TESTS.md`.

# v0.2.204 — Touchscreen and final stabilization

- Reorder the Mesh Network workspace, bound table rendering to 50 rows, preserve loaded history and interface expansion, and serialize settings actions with refreshes.
- Add touch-sized controls, an offline Chromium smoke test, and a hardware acceptance checklist.
- See `docs/releases/200-299/RELEASE_0.2.204_TESTS.md`.

# v0.2.203 — Resource and privacy stabilization

- Single-flight passive inventory, skip occupied managers, fail-soft history storage and explicit storage usage.
- Close database handles across affected workspaces, restrict primary and node DB permissions, redact API request details and reject cross-site API reads.
- Clear history now disables recording atomically. See `docs/releases/200-299/RELEASE_0.2.203_TESTS.md`.

# v0.2.202 — Corrective stabilization

- Separate and migrate mesh observation history; compact the main database, preserve existing history, document separate offline backup.
- Explicit background consent, telemetry validation, complete cached route evidence, truthful collector outcomes and joined shutdown.
- Correlate Reticulum IPC replies, prevent new commands behind timed-out requests; fix weather version and unread regression fixture.
- See `docs/releases/200-299/RELEASE_0.2.202_TESTS.md`.

# v0.2.201 — Combined mesh monitoring release

- Opt-in background cache snapshot collection, persisted 15–600 second interval (default 30), automatic retention, collector diagnostics and shutdown.
- Searchable Reticulum cached next-hop association diagrams, expiry and interface context, and reported infrastructure inventory.
- No inferred neighbors, active radio requests, or verified reachability claims.

# v0.2.200 — Network activity and health

- Per-protocol inventory age, location, infrastructure and cached telemetry summaries.
- Recent source timestamps link to node details; no active radio polling.
- Unknown ages and missing measurements remain explicit.

# v0.2.199 — Local mesh history

- Opt-in changed inventory snapshots in the local SQLite database, with retention and explicit clearing.
- Node history includes cached telemetry, reported positions, source timestamps and capture times.
- History is sampled only on dashboard/map refresh; no new radio commands.

## OpenRF v0.2.198 — Node conversation shortcuts

Open node-specific Meshtastic history across recorded channels without changing the current draft or destination; sending is disabled in this history-only filter. Open MeshCore client threads and saved Reticulum contact threads using existing messaging pages. Block draft reassignment and attachment/recording interruption; cached Reticulum paths are not assumed to be LXMF contacts. Add close and scroll-to-details controls. No automatic connections or transmissions. See `docs/releases/100-199/RELEASE_0.2.198_TESTS.md`.

## OpenRF v0.2.197 — Reticulum cached destinations and interfaces

Read the running RNS instance’s existing path table and interface counters on dashboard refresh. Merge saved aliases by destination hash; distinguish cached paths from verified reachability, last-heard times and LXMF contacts. No path requests, announcements, connections, geographic inference or new persistence. See `docs/releases/100-199/RELEASE_0.2.197_TESTS.md`.

## OpenRF v0.2.196 — MeshCore map inventory

Preserve SDK contact advert coordinates and timestamps, identify repeater roles, and distinguish map markers by protocol and infrastructure. Stored advert timestamps are not local reception times. Use the existing MeshCore contact refresh to update the inventory. No automatic radio requests or new storage.

## OpenRF v0.2.195 — Mesh Network Dashboard, Stage 1

- Add read-only protocol summaries, searchable and sortable node inventory, node details, and messaging shortcuts.
- Snapshot the connected Meshtastic SDK node database; preserve historical correspondent and saved-contact provenance.
- Add opt-in shared vector/raster map layers for reported mesh positions and infrastructure. MeshCore and Reticulum positions are not yet supported by their existing adapters.
- No new persistent data, automatic connections, radio commands or topology inference. See `docs/releases/100-199/RELEASE_0.2.195_TESTS.md`.

