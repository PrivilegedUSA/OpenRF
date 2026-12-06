## OpenRF v0.2.323 — Phase 0J CI parser compatibility

- Resolve the Ruff 0.11.13 syntax diagnostic reported in GitHub Actions run #241 by splitting the preview-slot regression test setup into separate statements and renaming its `match` mock to `camera_match`. Test assertions, application behavior, pinned tools and lint/type gates remain unchanged. Local Ruff/mypy execution remains unavailable; CI confirmation required. See [validation](docs/RELEASE_0.2.323_TESTS.md).

## OpenRF v0.2.322 — Phase 0J Debian packaging checks

- Inspect Debian payloads without installation; check the actual 64-bit ELF machine, executable permissions, backend version, dependency groups, required notices, safe paths and internal links. Compare managed app files and notices with source when building via the existing launcher.
- Include map/third-party notices and existing data-license texts in Electron installer resources; correct outdated bundled-asset descriptions. No claim of completed redistribution review.
- Add opt-in amd64/arm64 Debian build jobs on manual GitHub workflow dispatch (no new default push build jobs). Synthetic Debian archives exercise both architecture checks without running Electron. Actual installer builds, Ruff/mypy execution and target-platform testing remain pending. See [Phase 0J](docs/PHASE_0J_PACKAGING.md).

## OpenRF v0.2.321 — Phase 0J developer quality and release validation

- Add pinned developer-only Ruff/mypy and packaging tools, conservative first-party lint rules and strict type checking for the router and response policy modules. Run on the Python 3.11 CI leg; no mandatory runtime dependencies or mass formatting. Actual Ruff/mypy execution remains pending (unavailable locally).
- Synchronize frontend cache keys, generated HTML, Electron root versions and bundle example from the canonical Python version. Current-version regression fixtures use that version dynamically; keep archived Android and historical release records unchanged.
- Harden complete ZIP validation against invalid Windows paths, collisions, reserved/private artifact names, invalid manifests and inconsistent release identifiers; validate required source, metadata and frontend inventory. Publish the archive atomically only after successful verification; CI exercises repeatable staged builds. No application behavior, data schema or hardware changes. Phase 0J remains underway. See [Phase 0J](docs/PHASE_0J_PACKAGING.md).

## OpenRF v0.2.320 — Phase 0J packaging foundation

- Add standard Python package metadata with Python >=3.11, zero mandatory runtime dependencies, optional extras for existing integrations, and a local `openrf` entry point. Keep the cumulative ZIP and source launchers unchanged.
- Make GitHub and local testing share one preflight, including tests/tools compilation, best-effort minimum grammar checks, generated HTML and Electron syntax. Add offline temporary wheel build/content/installed-server smoke check; exclude Python build artifacts from ZIP. No wheel publication, new runtime dependency, application behavior or schema change. See [Phase 0J](docs/PHASE_0J_PACKAGING.md).

## OpenRF v0.2.319 — Phase 0I optional service registry validation

- Finalize the startup-only optional service registry with 34 records and 27 configurable disable IDs. Reject conflicting service attribute ownership and invalid allowlist registrations; seal the registry before serving requests. Exercise each disable option independently and preserve the default startup configuration. See [optional feature architecture](docs/PHASE_0I_OPTIONAL_FEATURES.md).

## OpenRF v0.2.316 — Phase 0I optional receiver and Bluetooth modules

- Register eight additional startup-configurable services: SDR capture, RTL-433 weather receiver, radio receiver, channel scanning, APRS, external audio, live audio and Bluetooth file transfer. Channel scanning depends on the radio receiver. Disabled or unavailable services return authenticated 503 responses. Keep receiver arbitration and consent gates, existing files and default startup behavior.
- Add an on-demand, read-only App Settings module status panel. Initialization is not hardware readiness. No runtime switching, schema, authentication or new dependencies. See [optional feature architecture](docs/PHASE_0I_OPTIONAL_FEATURES.md).

## OpenRF v0.2.315 — Phase 0I optional reference services

- Register the three public mesh directories, cellular reference catalog and coverage transfer manager as optional startup services; preserve default initialization and saved files. Defer their direct imports into factories, return authenticated 503 responses when unavailable, and block coverage transfer initialization if the catalog is disabled or unavailable.
- Coverage transfer disable leaves installed coverage and read-only inventory available. Document remaining mandatory and unregistered service groups. No runtime toggling, schema, UI or authentication changes. See [optional feature architecture](docs/PHASE_0I_OPTIONAL_FEATURES.md).

## OpenRF v0.2.314 — Phase 0I optional service registry

- Introduce startup-only optional feature registry with seven service records, explicit dependency checks, isolated expected initialization failures, and authenticated `/api/device/features` diagnostics.
- Add opt-in `OPENRF_DISABLED_FEATURES` allowlist for five components; defaults unchanged, existing files preserved, disabled/dependent endpoints return unavailable. No runtime plugin loading, new dependencies, schema or login changes. See [optional feature architecture](docs/PHASE_0I_OPTIONAL_FEATURES.md).

## OpenRF v0.2.313 — Phase 0H surveillance ownership

- Retain schedule and motion recording ownership until cleanup completes, prevent stale timers stopping replacement recordings, and drain timer workers before releasing the recorder. See docs/PHASE_0H_RESOURCE_AUDIT.md.

## OpenRF v0.2.312 — Phase 0H messaging and transfer shutdown

- Retain mesh serial sessions and Reticulum workers on incomplete cleanup, reserve their ports, reject replacement sessions until cleanup completes, and make stop/disconnect retryable. Preserve asynchronous MeshCore shutdown ownership. Defer mesh service shutdown while the monitor remains active.
- Clean up failed Bluetooth worker launches, cancel accepted connections and await transfer threads. Display stopping states in messaging controls. No schema, dependency or authentication changes. See [resource audit](docs/PHASE_0H_RESOURCE_AUDIT.md) and [validation](docs/releases/300-319/RELEASE_0.2.312_TESTS.md).

## OpenRF v0.2.311 — Phase 0H guest and recording shutdown

- Drain guest HTTP handlers before closing their reader, retain incomplete sharing sessions for retry, and recover partial guest-server startup failures.
- Preserve recording and native reader subprocess ownership on failed shutdown, report incomplete live motion cleanup and defer recorder shutdown until its producers stop. No schema or login changes. See [resource audit](docs/PHASE_0H_RESOURCE_AUDIT.md).

## OpenRF v0.2.306 — Phase 0H download worker lifecycle

- Recover failed topo/trip and nationwide camera worker launches; retain thread ownership and reject new work after shutdown. Add bounded shutdown waits and report workers still active.
- Check cancellation before map publication and inside national camera transactions; preserve atomic publication and prior data. Add seven regression tests. No schema, authentication or UI changes. See [resource audit](docs/PHASE_0H_RESOURCE_AUDIT.md).

## OpenRF v0.2.305 — Phase 0H resource ownership and worker recovery

- Close SQLite fixture connections and protect mesh-history setup failures; recover failed regional camera worker launches and return isolated job-status snapshots. No schema, login or hardware changes. See [resource audit](docs/PHASE_0H_RESOURCE_AUDIT.md).

## OpenRF v0.2.304 — Phase 0H SQLite resource lifetime

- Close raster MBTiles connections explicitly on catalog, sample and tile reads; close both source and staging connections before validating/publishing local map subsets, retaining transaction and rollback behavior.
- Close SQLite handles when weather PRAGMA setup, Meshtastic history permissions, Reticulum initialization, or emergency backup secondary connection creation fails.
- Add seven explicit lifetime regression tests. Preserve database schemas, existing security policies, application behavior and private data. Phase 0H begins; authenticated native Kiwix and native-device validation remain deferred 0G gates.

## OpenRF v0.2.303 — Phase 0G native reader security policy

- Require exclusive IPv4 loopback listener ownership on the selected port across both procfs TCP tables; reject other IPv4 addresses and IPv6 listeners on that port. Fail closed when verification is unavailable.
- Add optional `OPENRF_DISABLE_NATIVE_KIWIX=1` launch policy for all managed Kiwix readers, including guest browsing and AI ZIM retrieval. Keep indexed files, original downloads and non-ZIM features available. Report disabled state explicitly and hide guest browsing links. Default behavior remains enabled; direct native Kiwix HTTP is still unauthenticated on loopback.
- No 0H work, new runtime dependencies or admin login changes. Native Kiwix authentication/isolation remains an open design and target-device validation gate.

## OpenRF v0.2.302 — Phase 0G native browser frame boundaries

- Restrict privileged Electron IPC (browser control and microphone arm/disarm) to the actual main frame of the trusted OpenRF shell, with an exact local origin and shell document path. Revoke the temporary microphone grant on cross-document main-frame navigation; require the requesting frame to be the main shell for permission checks and audio-only permission requests.
- Guard main-window navigation and redirects, preserve Kiwix subframe navigation, reject non-public-address top-level redirects in native browser tabs, and explicitly deny direct browser device permissions and display capture in both native sessions. Align local hostname suffix rejection in the standard browser and native browser.
- No backend, native Kiwix, guest sharing, map, radio or calculator implementation changes. Hostname validation is not DNS/IP-level network isolation. Native Electron/Chromium runtime and Kiwix tests remain open; Phase 0G remains underway.

## OpenRF v0.2.301 — Phase 0G native reader listener verification

- Require the launched Kiwix child to own the selected IPv4 loopback listening socket before probing HTTP or publishing a reader URL; revoke the reader session if ownership is lost. Guest text browsing and multi-archive search inherit the check.
- Preserve the existing login, reader sandbox, guest selection and archive workflows. Linux procfs access is required for verification. Native Kiwix HTTP is still unauthenticated on loopback; real Kiwix and browser validation remain outstanding. No Phase 0H changes.

## OpenRF v0.2.300 — Phase 0G credential lifecycle and guest security

- Harden local credential publication, normal shutdown and startup-error cleanup, and the independent guest listener. Existing login, map, browser and sharing workflows remain supported; see [security notes](docs/PHASE_0G_SECURITY.md).
- v0.2.299 introduced response-specific security policies, administrative frame denial and reader-port checks. Native reader and real browser/Electron validation remain open.

## OpenRF v0.2.298 — Python 3.11 CI compatibility hotfix

- Fix the nested f-string quotation in the Survival Library checksum-mismatch regression without changing the fixture data or application logic. Compile the Python test and tool sources before running CI tests.
- No new Phase 0G changes; resume security hardening after the hotfix. Existing native Kiwix and hardware validation remain open.

## OpenRF v0.2.297 — Phase 0G local authentication foundation

- Default-enable per-launch random Basic/Bearer credentials at the central HTTP boundary before private API dispatch, including early upload routes. Keep the loopback-only health status/version and public static assets available. Publish a private Linux/WSL credential file and integrate the optional Electron launcher with exact local origin/realm checks.
- Tighten Host, Origin, Fetch Metadata and CSP rules. Keep Kiwix and the existing guest-sharing server unchanged. No remote administrative listener or new portal. Preserve current browser/frame and inline-style functionality pending verified CSP separation.
- **New browser login:** username `openrf`; run `cat ~/.local/share/openrf/runtime/admin-8765.token` in a second WSL/Linux terminal for the current launch password (replace 8765 for a custom port). See [security notes](docs/PHASE_0G_SECURITY.md). Do not share the password or save it in Git. Browser/Electron startup and native reader testing remain open; 0G is not complete.

## OpenRF v0.2.296 — Phase 0F shared state ownership

- Continue only Phase 0F from reconciled v0.2.295. Move all eight identified cross-workspace bindings and 14 initial defaults into the existing state factory (118 fields total), keeping original preference reads and event registration order. Keep GPS fixes, cache entries and timer handles in memory only.
- Preserve the seven affected workspace/event module bodies except for state qualification. Preserve prior event names, shared object identity and feature-private state. Add native-module checks for dialog cancellation, stale GPS callbacks, topo polling and address cache/provider ownership.
- No new persistence, visual changes, runtime dependencies or 0G work. Browser startup/lifecycle, native Kiwix and physical hardware testing remain outstanding.

## OpenRF v0.2.295 — Phase 0F browser preference boundary

- Continue only Phase 0F from reconciled v0.2.294. Consolidate all 30 first-party browser storage operations in 11 consuming scripts through a shared, explicit local/session storage API and central reload detection. Retain existing keys, values, scope, validation, and feature-specific fallback policies; no new storage or network operations.
- Preserve tab/scroll restoration, map settings, navigation preferences, browser bookmarks, cellular coverage selections and unread counters. Add tests for storage scope isolation, absent/blocked storage, quota errors, reload semantics and the centralized boundary. Record state and event ownership in docs/PHASE_0F_STATE_OWNERSHIP.md.
- Remaining cross-workspace mutable state and event ownership migration stays in 0F; native browser testing, Kiwix troubleshooting and physical hardware verification remain outstanding. No visual changes or 0G work.

## OpenRF v0.2.294 — Phase 0F shared state and page lifecycle foundation

- Start only Phase 0F from reconciled v0.2.293. Centralize the initial shared application state factory in frontend-core.js; retain the existing mutable state identity, subsequent preference initialization and feature-private state. No new persistence or automatic network/hardware actions.
- Centralize page lifecycle event planning and synchronous native document dispatch, preserving names, order, repeated selections, hide notifications and map initialization order. Keep existing feature listeners unchanged. No runtime dependencies or markup changes beyond cache/version keys.
- Add regression coverage for exact baseline state defaults, independent collections, all 20 page event sequences, repeat selections and real showPage navigation consent/order. Additional shared state ownership and cross-feature event audit remain within 0F. Browser validation for 0E is still open.

## OpenRF v0.2.293 — Phase 0E frontend dependency and startup contract

- Continue only 0E from reconciled v0.2.292. Convert nine scoped, inert helper scripts to native browser module loading, preserving their source, existing namespaces, parser order and CommonJS test compatibility.
- Replace implicit publication of every workspace export with an explicit 304-name contract across 22 imported modules. Preflight the complete contract for export drift, collisions and availability before publishing bindings. No state redesign or new runtime dependencies.
- Record the ordered 76-script HTML entry list and 22 imported workspace dependencies. Regression checks exercise all 98 served script URLs, MIME types and Host rejection, compare the nine helpers in classic and module contexts, and verify that a late collision or unexpected export cannot partially publish the bridge.
- Remaining classic feature scripts are already privately scoped (IIFEs), apart from the shared app shell; retain these intentionally until an explicit dependency/state migration is safe. The map vendor script remains unchanged. App state/event lifecycle work belongs to 0F, and feature initialization/lifecycle changes belong to 0I. Native browser startup and layout are not validated; Chromium navigation was blocked by environment policy. 0E is not marked fully complete.

## OpenRF v0.2.292 — Phase 0E application shell and capture separation

- Continue Phase 0E from reconciled v0.2.291 only; no 0F state redesign.
- Move 32 functions (application shell, map controls, manual observation UI, scan capture) into two native modules, and 18 additional event/startup groups into the event-binding module. Preserve original bodies and invocation positions; central app.js is 579 lines.
- Retain shared state, preferences, and classic compatibility globals until a separately validated migration. The native entry exports 304 bindings. Preserve existing APIs, consent, map data, and the Survival Library and Field Toolkit implementations.
- Add regression checks for all 50 extracted source bodies and the real native scan-capture module's confirmation, scan-time observer fix and single-use receipt behavior. Real browser navigation is still blocked by the test environment; 0E remains open.

## OpenRF v0.2.291 — Phase 0E navigation and startup separation

- Continue Phase 0E from the reconciled v0.2.290 source, without starting 0F.
- Extract 40 offline-map, navigation and application-startup groups (861 original lines) into explicit native module functions. Preserve source bodies, original invocation order, and cross-module lexical bindings.
- Retain the consent and privacy guards, hardware interfaces and existing page markup. All Survival Library, Kiwix, AI, Kolibri and Field Toolkit source logic is unchanged.
- New tests verify the original source hashes, actual module registration, explicit GPS and recording gates, and startup success/fallback. Browser and physical validation remain outstanding.

## OpenRF v0.2.290 — Reconciliation candidate

Merge the v0.2.289 Survival Library branch and the separate v0.2.280 architecture branch. Overlapping historical version numbers refer to separate branches. Phase 0E remains underway; no live Kiwix, hardware or browser validation is implied. See docs/BRANCH_RECONCILIATION.md.

## OpenRF v0.2.289 — Kiwix mirror recovery

- Continue past DNS, HTTP and unsuitable response errors on official endpoints; remove obsolete lbo host from fallback attempts.
- Use exact HTTPS archive URLs from publisher Metalink metadata after direct endpoints fail, with pinned SHA-256 and size checks, public DNS check, and strict redirect restrictions. Preserve existing partials and show attempted endpoint errors.
- No live archive download verified.

## OpenRF v0.2.288 — Archive size validation and Kolibri port support

- Try alternate official Kiwix endpoints if archive length, encoding, MIME type or range headers disagree. Reconcile stale catalog sizes only against exact-filename Metalink metadata with matching SHA-256; retain partials, require explicit Resume for increases over 1 MiB, recheck free space and verify the complete file before publication.
- Respect the explicit `KOLIBRI_HTTP_PORT` environment variable in local education checks and launch link; port identity remains unverified. Add the Kolibri virtual environment to PATH when starting OpenRF.

## OpenRF v0.2.287 — English reference catalog and download reliability

- Display English-containing Kiwix entries only, including old cached metadata; remove language dropdown. Local files and old download jobs are retained.
- Align survival pack checkboxes in four responsive columns, simplify catalog filters, and use compact teal progress bars.
- On HTTP 404/410, retry publisher checksum requests on official Kiwix endpoints and use strictly validated Metalink SHA-256 metadata if needed. Retry archive requests on official endpoints; report metadata versus archive failures. Preserve exact archive edition, strict range resume, mandatory SHA-256 verification, and no-overwrite publication. Non-official redirects remain refused.

## OpenRF v0.2.286 — Survival Library navigation and approval polish

- Keep local AI approval checked for the current open page, not persisted across reloads. Every question still requires explicit submission; model download/removal confirmations remain separate.
- Switching Survival Library subtabs or using Back to library navigation scrolls to the library card, below the sticky Emergency tabs, instead of the page top.
- Place storage configuration shortcuts inside the indexed-library and archive-download cards, not as standalone rows above them.
- Save completed local AI answers manually, or opt in to automatic saving in Settings. Search, reopen and delete saved snapshots (question, model, answer and original excerpts) without inference. Private SQLite storage; off by default, maximum 500 entries; not shared or exported.

## OpenRF v0.2.285 — Survival Library navigation delivery fix

- Register the Survival Library tab controller in the local HTTP static allowlist.
- Add a real HTTP regression test for every script and stylesheet referenced by the main UI. No model or archive download is automatic.

## OpenRF v0.2.284 — Survival Library organization and AI feedback

- Four local subviews: AI Assistant, Library, Downloads and Settings. Keep all original controls and data, move storage/model setup out of daily reading, and reveal reader on citation navigation.
- Consistent card, field, checkbox and button spacing; visible accordion chevrons and pointer cursors.
- Replace native AI ask/model-download confirmation with explicit inline approval. Show missing model/question/approval feedback and local request state. Live Ollama testing remains pending.

## OpenRF v0.2.283 — Clean source bundle and Survival Library corrections

- Build with the official source-only release builder; exclude Python bytecode and cache files. Correct indexed-library card markup and preserve prior release notes. Auto-select a sole installed AI model and provide a missing-question message.

## OpenRF v0.2.282 — Survival Library AI layout and spacing pass

- Reorganize Emergency → Survival Library so the Offline reference assistant is visible near the top instead of hidden inside an accordion.
- Move the Built-in Survival Handbook lower on the page and collapse it by default so it no longer blocks quicker access to library tools.
- Wrap the indexed-file search area in its own card and add consistent spacing between library cards, labels, button rows and pager controls.
- Make the AI answer area permanently visible with clearer idle, working, success and failure states, and auto-scroll results into view after local search or model requests.

## OpenRF v0.2.281 — Survival Library hands-on UI refinements

- Space handbook accordions and adjacent library panels. Put storage actions on a separate wrapping row under the full-width folder input.
- Keep all six Emergency tabs on one row, with horizontal scrolling on narrow screens and an opaque sticky backing. Preserve tab state and scroll behavior.
- Refresh library introduction and local path example. No backend feature changes.

## OpenRF v0.2.280 — Survival Library Enhancement 8 (Phase 17)

Optional Kolibri channel inventory and trusted removable-media import through its native CLI; separate education panel, local service and home filesystem information, and links to native course administration and online channel discovery. See [Survival Library](docs/SURVIVAL_LIBRARY.md) and [validation checklist](docs/SURVIVAL_LIBRARY_VALIDATION.md).

## OpenRF v0.2.279 — Survival Library Enhancement 7 (Phase 16)

Optional local Ollama model inventory, recommended model presets, explicitly confirmed model downloads and removal. See [Survival Library](docs/SURVIVAL_LIBRARY.md).

## OpenRF v0.2.278 — Survival Library Enhancement 6 (Phase 15)

Copy selected resources or all present indexed files to a separate mounted library directory with persistent pause/resume, SHA-256 verification, duplicate checks and portable labels. Original files are retained. See [Survival Library](docs/SURVIVAL_LIBRARY.md).

## OpenRF v0.2.277 — Survival Library Enhancement 5

Optional HTTPS for local guest library sharing, with offline per-session certificates and a displayed SHA-256 fingerprint. Requires OpenSSL. Verify the certificate on the guest device before entering credentials; never blindly accept a warning. See [Survival Library](docs/SURVIVAL_LIBRARY.md).

## OpenRF v0.2.276 — Survival Library Enhancement 4

Scan an offline-generated QR code to open a temporary shared library address on a nearby phone. Credentials remain separate. See [Survival Library](docs/SURVIVAL_LIBRARY.md).

## OpenRF v0.2.275 — Survival Library Enhancement 3

Browse selected shared ZIM archives from guest browsers via authenticated local keyword search and text articles with internal links. No guest Kiwix installation, no raw archive markup or remote content. See [Survival Library](docs/SURVIVAL_LIBRARY.md).

## OpenRF v0.2.274 — Survival Library Enhancement 2

Search selected ZIM archives via temporary native Kiwix readers and use bounded article excerpts as offline AI references. Source buttons reopen original articles. No duplicated ZIM index. See [Survival Library](docs/SURVIVAL_LIBRARY.md).

## OpenRF v0.2.273 — Survival Library Enhancement 1

Search selected PDF and EPUB text without AI, or use the same page/chapter-linked excerpts in the local reference assistant. Optional Poppler `pdftotext` for PDFs; private bounded extracted-text cache with a clear control. See [Survival Library](docs/SURVIVAL_LIBRARY.md).

## OpenRF v0.2.272 — Survival Library Phase 9

Optional local reference assistant for the built-in handbook and selected TXT/HTML references using a separately installed, cloud-disabled Ollama service. Displays original source excerpts and installed model readiness; no automatic model downloads. Optional Kolibri default-local-server link and readiness check. See [Survival Library](docs/SURVIVAL_LIBRARY.md) and [hands-on validation checklist](docs/SURVIVAL_LIBRARY_VALIDATION.md).

## OpenRF v0.2.271 — Survival Library Phase 8

Select indexed files for temporary password-protected, read-only sharing on a trusted local IPv4 network. A separate guest server offers text previews and file downloads; ZIMs require a compatible guest reader. Export a portable metadata manifest and restore matching labels after copying/scanning files. The main API stays loopback-only. See [Survival Library](docs/SURVIVAL_LIBRARY.md).

## OpenRF v0.2.270 — Survival Library Phase 7

Preview eight curated English offline reference packs, select compact or illustrated editions, and stage deduplicated archive downloads with a storage estimate. Resume staged jobs individually. Includes personal document readers, the built-in handbook, Kiwix search/bookmarks and all prior phases. See [Survival Library](docs/SURVIVAL_LIBRARY.md).

## OpenRF v0.2.269 — Survival Library Phase 6

Search inside a selected local ZIM, save article bookmarks and archive favorites, and reopen recent locations. Includes the built-in handbook, offline catalog and explicit resumable archive downloads from earlier phases. See [Survival Library](docs/SURVIVAL_LIBRARY.md).

## OpenRF v0.2.265 — Survival Library Phase 2

Open indexed local ZIM archives using optional native `kiwix-serve`, in an isolated loopback reader frame. Use the default local folder button for automatic directory creation. At this phase, downloads were not yet available. See `docs/SURVIVAL_LIBRARY.md`.

## OpenRF v0.2.264 — Survival Library Phase 1

Emergency → Survival Library inventories existing offline archives and documents in a dedicated local or external directory. Save the folder, scan explicitly, search filenames and check storage/Kiwix readiness. Readers and downloads are not yet implemented. See `docs/SURVIVAL_LIBRARY.md`.

## OpenRF v0.2.263 — CI and radio asset fixes

Restores serving of the existing CAT and Bluetooth radio scripts, synchronizes the weather source version, and fixes the stale emergency asset regression assertion. Transmission remains locked.

## OpenRF v0.2.261 — Radio hardware validation preparation

See `docs/HAM_HARDWARE_VALIDATION.md` for the reference controller, hardware design decisions and bench gates. The C++ host model has no device outputs; actual transmit integration remains locked and incomplete. Weather Station, Surveillance, Emergency, Hardware and Ham Radio use shared tabs; switching tabs resets scroll, while refresh restores the current tab and saved scroll.

## OpenRF v0.2.260 — Offline ham radio operating console

Ham Radio → Inspect radio interfaces → Live external radio reception. Select the enumerated AIOC or manually confirmed DigiRig-style USB capture endpoint, confirm a physically receive-only setup, and start listening. Short samples remain available. Requires `alsa-utils` and Linux-visible radio audio hardware. The separate browser microphone meter and PTT rehearsal do not transmit. No hardware tuning or transmit control yet. See docs/AMATEUR_RADIO_ROADMAP.md.

## OpenRF v0.2.250 — Ham radio interface foundation

Inspect passive Linux USB radio-interface readiness in Ham Radio. AIOC descriptor matching, generic USB audio/serial candidates, driver profiles and explicit transmit lockout. No live radio control or microphone/PTT yet. Existing CHIRP profiles and RTL-SDR receiver unchanged. See docs/AMATEUR_RADIO_ROADMAP.md.

## OpenRF v0.2.249 — Multiscale coverage cache and storage tools

Resume a saved download/update queue after restarting OpenRF, cancel remaining work without deleting installed packs, and update all eligible installed states from a configured trusted catalog. Storage estimates and state-by-state queue status are shown in Offline coverage downloads. Existing coverage does not need to be rebuilt. See docs/COVERAGE_DOWNLOADS.md.

## OpenRF v0.2.246 — Coverage distribution staging

Prepare compressed coverage packs, publish only after rights confirmation, and fetch a trusted catalog explicitly. See docs/COVERAGE_DISTRIBUTION.md. No existing coverage rebuild.

## OpenRF v0.2.245 — Coverage map performance

Skip verified out-of-view FCC packs, reuse read-side metadata and overview caches, and display completed carrier layers progressively. Coverage styling and existing state packs are unchanged. No recompilation needed. See docs/COVERAGE_DOWNLOADS.md.

## OpenRF v0.2.244 — Trip-based cellular coverage downloads

Check a planned driving or walking route from Directions or Trips & Maps, then review suggested state packs in Offline coverage downloads. No route data leaves the local API. No coverage database rebuild. See docs/COVERAGE_DOWNLOADS.md.

## OpenRF v0.2.243 — Installed coverage management

Inspect installed state packs and storage, remove eligible standalone packs, and download verified newer revisions from an operator-configured published catalog. Compiler activity blocks maintenance; legacy originals remain protected. See docs/COVERAGE_DOWNLOADS.md. No map styling changes or public hosting.

## OpenRF v0.2.237 — Restore v0.2.233 coverage rendering

Restore v0.2.233 solid translucent carrier fills and overview behavior. Retain serialized viewport loads, last successful coverage during retries, and safe client disconnect handling. No coverage rebuild required.

## OpenRF v0.2.232 — Compact FCC coverage and GeoPackage input

Optional shared state packs preserve original geometry at existing precision and carrier profiles. Convert existing packs locally, activate only after validation, and deactivate to return to originals. FCC H3 shapefile and GeoPackage archives supported. See docs/FCC_COVERAGE_COMPILER.md.

## OpenRF v0.2.231 — Carrier information hover styling

Offline FCC layers remain visible at wide zoom levels with a labeled coarse report-density grid; zoom in for original polygons. Existing compiled carrier packs work without rebuilding.

## OpenRF v0.2.228 — Provider-specific FCC coverage compiler

C/M/R markers retain their network identity when clustered; compact count badges show group size. No database or provider changes.

## OpenRF v0.2.222 — Borderless mesh pins and feature focus

Consistent compact mesh pin sizes and Snap to location actions for reported map features. No data or provider changes.

## OpenRF v0.2.221 — High-contrast mesh markers

Bright mesh colors, anchored multi-network overlap badges with separate network details, no marker repulsion or leader lines. Existing coordinates and caches unchanged.

## OpenRF v0.2.220 — Separate public mesh map markers

Public directory clusters are network-specific on both renderers. Colliding markers are visually offset while reported positions and caches are unchanged.

## OpenRF v0.2.219 — Public Reticulum map and camera retry

Manual REPMAP public infrastructure snapshot, independent offline cache and layers; excludes estimated locations. Temporary traffic-provider errors retry with bounded backoff and separate warnings. See changelog.

## OpenRF v0.2.218 — Public Meshtastic map and camera progress cleanup

Manual MeshMap.net directory refresh, separate offline cache, approximate public node/ router layers and compact camera progress bars. The nationwide traffic refresh additionally downloads official Chicago speed and red-light camera reports from the City Data Portal (portal terms apply). Each source has an independent cache; counts are source reports and can overlap. This site provides applications using data that has been modified for use from its original source, www.cityofchicago.org, the official website of the City of Chicago. No agency data is distributed in this source archive. See CHANGELOG.md.

## OpenRF v0.2.217 — Nationwide camera databases

One optional update starts independent ALPR and speed/red-light snapshot jobs. Traffic data from [SpeedCams.world](https://speedcams.world/download/united-states), © OpenStreetMap contributors ([ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)), saved in separate local SQLite tables. Counts and provider errors displayed separately; regional Overpass import remains under Advanced. Nationwide describes geographic scope, not completeness or verified operation. Traffic provider live connectivity unverified; mobile reports excluded. No personal data transmitted, no private reports or existing cache deleted.

## OpenRF v0.2.216 — Separate traffic-camera downloads

Regional map imports request speed and red-light cameras only; nationwide ALPR download remains independent. Both actions share one Camera locations section. Single dividers separate map-layer sections. Existing data and preferences retained.

## OpenRF v0.2.215 — Compact camera controls and regional retry

Camera locations now sit above public mesh layers. Transient gateway/timeouts may trigger a bounded smaller-area retry; selected camera types are filtered before the map result limit. See `docs/releases/200-299/RELEASE_0.2.215_TESTS.md`.

## OpenRF v0.2.214 — Basemap restoration and camera import jobs

Regional OSM camera imports now run as local server jobs with reload-safe progress, fallback diagnostics and per-category results. Basemap changes use a full MapLibre style reload to restore application overlays. See `docs/releases/200-299/RELEASE_0.2.214_TESTS.md`.

## OpenRF v0.2.211 — Persistent mesh layers and regional camera import

Public and local mesh layer switches persist using browser-local preferences. Mesh pins are smaller with unchanged label font sizes. The regional OSM import in Map → Layers → Camera locations now supports tagged ALPR, speed and red-light enforcement devices, saved locally as community reports. Enable the relevant camera switches to display them. The nationwide snapshot still covers ALPR only. Cellular observations are distinct from public tower locations or carrier coverage; those public layers and additional public mesh providers remain planned. See `docs/releases/200-299/RELEASE_0.2.211_TESTS.md`.

## OpenRF v0.2.210 — Map palette refinement

Red-light cameras are red, speed cameras yellow and ALPR/Flock orange. Includes the compact borderless map styling from v0.2.209. See `docs/releases/200-299/RELEASE_0.2.210_TESTS.md`.

## OpenRF v0.2.208 — Public MeshCore directory compatibility

Map layers now include a separate public MeshCore directory with manual download, offline cache and clustered markers; local radio layers remain independent. Public Meshtastic and Reticulum providers are planned, not yet integrated. See `docs/releases/200-299/RELEASE_0.2.208_TESTS.md`.

## OpenRF v0.2.205 — Map layer and feature-info fixes

Mesh layers now show reported position counts and inventory availability. Camera and survey feature popups dismiss on workspace/menu changes and layer changes. The mesh map uses locally available radio node positions, not a public mesh directory. See `docs/releases/200-299/RELEASE_0.2.205_TESTS.md`.

## OpenRF v0.2.201 — Combined mesh monitoring

Passive background recording, cached Reticulum topology evidence, infrastructure and collector diagnostics. See `docs/releases/200-299/RELEASE_0.2.201_TESTS.md`.

## OpenRF v0.2.200 — Network activity and health

Expandable mesh inventory statistics and source-timestamp activity summaries. See `docs/releases/200-299/RELEASE_0.2.200_TESTS.md`.

## OpenRF v0.2.199 — Node conversation shortcuts

Open node-specific Meshtastic history across recorded channels without changing the current draft or destination; sending is disabled in this history-only filter. Open MeshCore client threads and saved Reticulum contact threads using existing messaging pages. Block draft reassignment and attachment/recording interruption; cached Reticulum paths are not assumed to be LXMF contacts. Add close and scroll-to-details controls. No automatic connections or transmissions. See `docs/releases/100-199/RELEASE_0.2.199_TESTS.md`.

## OpenRF v0.2.197 — Reticulum cached destinations and interfaces

Read the running RNS instance’s existing path table and interface counters on dashboard refresh. Merge saved aliases by destination hash; distinguish cached paths from verified reachability, last-heard times and LXMF contacts. No path requests, announcements, connections, geographic inference or new persistence. See `docs/releases/100-199/RELEASE_0.2.197_TESTS.md`.

## OpenRF v0.2.196 — MeshCore map inventory

Preserve SDK contact advert coordinates and timestamps, identify repeater roles, and distinguish map markers by protocol and infrastructure. Stored advert timestamps are not local reception times. Use the existing MeshCore contact refresh to update the inventory. No automatic radio requests or new storage.

## v0.2.195 — Mesh Network Dashboard

Open Mesh Network in the sidebar to inspect local radio node records and contacts, search and sort the inventory, and view reported positions through the existing Map layers. No automatic radio connection or transmission. See `docs/releases/100-199/RELEASE_0.2.195_TESTS.md`.

## v0.2.194 — More readable Surveillance history table

Surveillance → Recordings now displays Camera history and Date range on a single row when there is enough space, with each dropdown resizing to fit. Narrow layouts still stack the fields rather than overflowing. History-table column headings are slightly larger, and every sortable header has smaller filled up/down triangles, with the active direction highlighted. All camera capture, sorting, playback, downloads and deletion logic is unchanged. See `docs/releases/100-199/RELEASE_0.2.194_TESTS.md`.

## v0.2.193 — Clearer Surveillance recording-history controls

Surveillance → Recordings now gives an expanded video/snapshot more breathing room above its player. Sortable table headers permanently show both up/down chevrons; the selected direction is emphasized. The recording list, existing camera and date filters, playback, download, and retention controls work as before. No webcam, audio or capture engine changes. See `docs/releases/100-199/RELEASE_0.2.193_TESTS.md`.

## v0.2.192 — Surveillance recording previews, filtering and optional audio

Surveillance → Recordings now shows small thumbnails from the beginning of finalized videos. Click a row's preview or date to open playback **inline under that row**; another selection closes the previous player. Click Date/time, Camera, Type, Status or Size to sort; filter by Today, Last 7 days, Last 30 days or All time, alongside the existing camera filter. In Surveillance → Cameras, **Include audio** is off by default: RTSP may include a track if the stream provides one, and USB cameras require selecting a separate ALSA microphone (not necessarily exposed in WSL). Audio in the saved file is verified with FFprobe when installed; playback includes standard browser volume controls. Capturing live audio, audio-device compatibility and NexiGo behavior have not been verified on physical hardware. See `docs/releases/100-199/RELEASE_0.2.192_TESTS.md`.

## v0.2.191 — Surveillance recordings list and refresh-safe tabs

Surveillance → Recordings now lists camera media in a compact table; click a recorded date or preview to open one video player (or snapshot) and its Download, Delete and motion-review controls. Recording still automatically saves on Stop & save; active MP4s are not playable until finalized. The Surveillance live preview no longer gets closed on each recording status refresh while the shared USB recorder is active. The shared USB path is still experimental: test with your own device. Selected tabs in Surveillance, Emergency, Hardware, Weather, Meshtastic, MeshCore and Reticulum now stay selected on page refresh, while a new application launch still opens the main Overview. See `docs/releases/100-199/RELEASE_0.2.191_TESTS.md`.

## v0.2.190 — Watch a USB camera while manually recording (experimental)

Surveillance now uses one USB camera capture reader for simultaneous manual MP4 recording and sampled on-screen MJPEG preview. The file is finalized when you press Stop & save. The browser preview may briefly reconnect when recording starts/stops; pause live viewing without interrupting a recording. User-triggered USB recording still releases the prior FFmpeg preview reader before it takes the device, but the **recorder's own shared output** supplies the replacement preview. This is not yet verified with actual NexiGo or Raspberry Pi hardware. Recording-history video and actions remain within the card, and the Pause overlay now sits immediately right of the centered Record button. See `docs/releases/100-199/RELEASE_0.2.190_TESTS.md`.

## v0.2.189 — Cleaner Surveillance controls and USB recording compatibility

Surveillance previews now show centered Record, Pause, Snapshot, opt-in Motion and History overlays, with separate digital zoom and supported camera PTZ on the right. History cards have bottom-aligned actions. The local server releases a USB camera's preview before user-requested recording or screenshots, so preview and capture are less likely to compete for `/dev/video0`; recording still requires stopping to finalize the MP4. No background recording has been enabled. The NexiGo/PTZ hardware behavior of this patch is not yet verified; see `docs/releases/100-199/RELEASE_0.2.189_TESTS.md`.

## v0.2.188 — Surveillance controls over video and recording history improvements

The Surveillance camera wall now puts primary actions directly on the video: round Record / square Stop & save, individual expand control, pause preview, snapshot, per-camera History, zoom and optional reported USB PTZ. Expand grid appears only when two camera preview requests are active. Camera recordings remain local; stop an in-progress recording to finalize it, then use Recordings to view/download it. A running FFmpeg process is not evidence of a valid MP4. Certain USB webcams may not support multiple simultaneous capture requests, so try pausing live preview before recording if you see failures. The updated software was browser-tested using clearly synthetic fixtures; this patch has not been exercised on the user's NexiGo or Raspberry Pi device. See `docs/releases/100-199/RELEASE_0.2.188_TESTS.md`.

## v0.2.187 — Cleaner Surveillance camera wall

Surveillance now uses a compact two-column grid when multiple cameras are saved, with one prominent **● Record** control, simple fullscreen and pause actions, a per-camera History shortcut, and a collapsed **Camera tools** area for snapshots, motion clips and digital preview zoom/drag. Camera-specific history filters appear in Recordings and Motion & Events. For Linux USB webcams, a separate explicitly opened **Device pan / tilt / zoom** panel can inspect and adjust *reported* V4L2 controls using optional `v4l2-ctl` (`v4l-utils`); a device-reported control may be electronic rather than physical movement. The features do not move cameras or record automatically. RTSP/ONVIF PTZ, Bluetooth pairing, portable-camera sleep/wake and hardware validation remain future work. See `docs/releases/100-199/RELEASE_0.2.187_TESTS.md` for test details and limitations.

## v0.2.186 — Surveillance preview wall and fullscreen controls

**Surveillance → Overview** now displays compact preview tiles for every saved camera. Opening Surveillance Overview requests up to two live feeds, without a separate View live step. More than two saved cameras remain visible but paused until a slot opens. Entering the **main OpenRF Overview** does not connect cameras; opening other Surveillance tabs or leaving Surveillance stops preview requests. Pausing a preview won't cause it to restart on subsequent status refreshes. A preview is not a recording.

Each tile contains fullscreen, Record/Stop recording, Screenshot, Motion clips, and Preview/Pause actions. Individual camera fullscreen keeps those controls; the fullscreen button becomes **Exit full screen** when active. Camera configuration and diagnostics live under the **Cameras** tab. **Motion clips** is a separate, opt-in frame-change monitor that may request 20-second recordings, not a person detector; see Motion & Events for sensitivity and event history. The normal schedules and local notifications remain unchanged. See `docs/releases/100-199/RELEASE_0.2.186_TESTS.md` for tests and limits.

## v0.2.185 — Camera picker, opt-in recording schedules, local motion alerts and camera sidebar icon

Surveillance → Cameras now shows detected Linux V4L2 video devices with their device labels and paths, and includes a **Refresh USB cameras** button; manual `/dev/videoN` entry remains available under Advanced. Enumeration does not open cameras and does not verify streaming. Windows-attached NexiGo webcams may not be visible within WSL without USB passthrough; actual webcam and Raspberry Pi tests remain outstanding.

A dedicated **Schedules** tab stores per-camera recurring weekday time windows in private SQLite. Every app launch starts DISARMED. **Arm schedules this session** requires confirmation before any scheduled camera connection or recording; Disarm stops only recordings started by the scheduler. Same-day local windows, one schedule per camera (max 16), at most two concurrent FFmpeg recordings, and max one-hour recording segments are supported. This is an opt-in scheduler, **not autonomous after reboot**, and requires OpenRF running. Failed starts are reported as errors without exposing RTSP credentials.

**Motion & Events** adds off-by-default in-app alerts for newly received live motion candidates, and an optional browser desktop-notification permission button. Alerts work only while the OpenRF UI stays open and refreshes, require an active user-started live motion monitor to produce new events, and do not use a cloud or external push service. Motion means frame changes, not person detection. The **Surveillance sidebar icon** is now a line-drawn camera instead of a TV-like symbol. No automatic radio/camera access is enabled on startup. See `docs/releases/100-199/RELEASE_0.2.185_TESTS.md`.

## v0.2.184 — Surveillance tabs and opt-in live motion clips

OpenRF opens on **Overview** on a fresh launch, while refreshing a page restores the current page. Surveillance is split into Overview, Cameras, Recordings and Motion & Events tabs with improved spacing. From a saved camera in Surveillance Overview, press **Start motion + clips** and confirm to request a bounded, real FFmpeg live motion monitor; choose live sensitivity under Motion & Events. Motion candidates can request local 20-second MP4 clips, with a 30-second cooldown. One monitor at a time, capped at 20 minutes and stopped explicitly or on page exit when possible. This uses real frame changes and does not identify people. No synthetic camera readings are shown to users; no monitoring or recording starts on app launch. Recording success is distinguished from FFmpeg process launch. The camera must allow the monitor and recorder to open the stream concurrently, which has not been verified on actual hardware. See `docs/releases/100-199/RELEASE_0.2.184_TESTS.md`.

## v0.2.183 — On-demand saved-video motion review

Surveillance now lets you explicitly analyze the first five minutes of a **completed local video recording** with FFmpeg, at two grayscale frames per second, at low/medium/high sensitivity. It records local SQLite scan receipts and timestamped **frame-change/motion candidates**, including zero-result scans, with a timeline and a manual removal control. This is offline **post-recording analysis**, not live motion detection or motion-triggered recording. No camera is contacted by opening Surveillance or running a review. See `docs/releases/100-199/RELEASE_0.2.183_TESTS.md`.

## v0.2.182 — Surveillance manual history retention

Surveillance now supports reviewing recordings and screenshots older than a selected number of days and explicitly confirming deletion of those reviewed items. No automatic cleanup occurs. Existing camera monitoring, recording, screenshots, local media and messaging remain. See `docs/releases/100-199/RELEASE_0.2.182_TESTS.md`.

## v0.2.181 — Surveillance Hub manual video recording and snapshots

Save compatible private RTSP and Linux USB V4L2 cameras; initiate live views, manual H.264 MP4 recording and JPEG snapshots on demand. Use the new private media history for playback, download and deletion. Requires FFmpeg; not hardware-verified, not ONVIF discovery, motion detection or remote access. See `docs/releases/100-199/RELEASE_0.2.181_TESTS.md`.

## v0.2.180 — Surveillance manual RTSP diagnostics

Surveillance now offers **Test connection** for individual saved cameras. It runs a bounded, user-requested ffprobe check and reports genuine video metadata or an explicit failure without disclosing private RTSP URLs. Requires ffprobe for diagnostics; no background checks, recording, or ONVIF discovery. See `docs/releases/100-199/RELEASE_0.2.180_TESTS.md`.

# OpenRF — Offline-First Navigation and RF Toolkit

OpenRF's original project source is licensed **GPL-3.0-or-later**; see the complete [GNU GPLv3 license text](LICENSE). Individually bundled or optional third-party components retain their own copyright and license notices.

## v0.2.179 — Surveillance: two-camera on-demand monitoring wall

The Surveillance section can now show up to two user-started RTSP previews side by side with independent stop/fullscreen controls and a Stop all action. The camera inventory remains passive; no recording, automatic checks or cloud access. This is Surveillance Stage 1B, not full ONVIF/USB support. See `docs/releases/100-199/RELEASE_0.2.179_TESTS.md`.

## v0.2.178 — Surveillance: camera inventory and opt-in RTSP previews

- Added a distinct **Surveillance** sidebar workspace (not the ALPR/Flock map layer), persistent private SQLite camera inventory and add/rename/edit/remove controls. Saved network identities are reported **NOT CHECKED**, never as live/connected.
- Added optional local FFmpeg RTSP-to-MJPEG live preview, started only by tapping **View live**. At most two concurrent streams and two frames per second, bounded to private IPv4 addresses; closes when leaving Surveillance. Missing FFmpeg or unresponsive camera does not result in fake footage. Preview is a low-frame-rate *actual* stream, not a high-performance full video player.
- Credentials in RTSP URLs stay in the user's SQLite file and are omitted from API camera inventory, but are **not encrypted at rest** and can be visible to the local OS process administrator while FFmpeg runs. Use a dedicated camera account. No automatic recording, USB/ONVIF discovery, hotspot pairing, alerts, or unattended probing is implemented yet.
- Includes isolated storage/HTTP/security and frontend regression checks, release packaging and verification notes in `docs/releases/100-199/RELEASE_0.2.178_TESTS.md`. **No physical camera, Raspberry Pi, WSL LAN video feed or Debian installer test is claimed.**

## v0.2.177 — Verify native Linux Debian installers before distributing

- **Installable OpenRF desktop:** Linux AMD64 and ARM64 `.deb` packaging remains opt-in. It bundles the Electron desktop shell and OpenRF Python/server source, with a normal app menu launcher; the installed OS must supply Python 3.11+ and GUI libraries. The original source ZIP and browser-only WSL experience still work. No automatic startup, LAN exposure or system service is added.
- **Local build command:** From PowerShell, run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\projects\OpenRF\tools\Build-OpenRF-Deb.ps1'` (or from Ubuntu run `bash tools/build-openrf-deb.sh both`). This performs the local Python/JS preflight, installs pinned build dependencies with npm, builds AMD64 and ARM64 packages and checks each resulting Debian archive's version, architecture, dependencies, desktop launcher, Python backend and license files. It never pushes to GitHub or installs the resulting packages.
- **Packaging cleanup:** The desktop package now uses the repository's GPL-3.0-or-later license, includes LICENSE and COPYRIGHT, and points at the real OpenRF GitHub project. Debian dependencies accept old/new GTK, accessibility and ALSA library names. Locally downloaded `node_modules` and `dist` build output are excluded from the managed source ZIP. See [v0.2.177 build and verification instructions](docs/releases/100-199/RELEASE_0.2.177_TESTS.md). A successful archive check is *not* a Raspberry Pi touchscreen or installed-app test.

## v0.2.176 — Export individual weather recordings and test locally

- **Session-specific weather CSV:** Weather Station → History → Recording sessions now has an **Export session CSV** action on each entry. It downloads up to 5,000 source-tagged saved readings belonging to that exact session, not unrelated archived/manual samples, with UTC observation, SI units, receipt/source and session IDs retained. Empty or failed sessions export a header-only file. Downloading history does not poll, open or connect to any weather instrument.
- **Windows-to-WSL test launcher:** Run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\projects\OpenRF\tools\Test-OpenRF.ps1'` from any PowerShell directory to execute Python compilation/unit tests and all JavaScript regression suites locally in WSL. From Ubuntu, run `bash tools/test-openrf-linux.sh` in the OpenRF folder. This uses the installed WSL `python3` and Node.js; GitHub's standard-runner Python 3.11/3.14 matrix remains the independent release check. Neither launcher commits or pushes to GitHub.
- **Preserved behavior:** Weather recording remains opt-in and below the dashboard metrics. Existing history, multi-day comparisons, freshness/threshold warnings, source attribution, optional devices and other OpenRF features are unchanged. See [v0.2.176 verification](docs/releases/100-199/RELEASE_0.2.176_TESTS.md).

## v0.2.175 — Saved-reading freshness and opt-in local weather warnings

- **Know how old the data is:** Weather Station → Dashboard now labels the selected station's last *saved* observation as recent, old or unknown, based on the OpenRF server's UTC clock and a selectable 5–120-minute age limit. An old archive entry is not proof that the physical station disconnected. Manual, imported and one-shot readings remain visibly source-tagged rather than presented as live.
- **Optional, per-station thresholds:** Save high/low temperature, wind gust and rain-rate limits in familiar °F, mph and inches/hour. Settings are stored in local SQLite, are disabled by default, and do not poll a sensor. The Dashboard displays warnings only when an explicitly started recorder is still running for that station and its latest saved reading belongs to that active session, has a recent receipt and comes from an eligible gateway/USB source. Serial readings with stale or unknown device age are excluded. Ecowitt readings remain *gateway reported and unverified*.
- **No surprise notifications:** This patch adds on-page warnings only—not system notifications, audible alarms, automatic checks while the Weather page is closed, outbound messages, alarms that persist in the background or external uploads. No reading or physical hardware state is invented. See [v0.2.175 verification](docs/releases/100-199/RELEASE_0.2.175_TESTS.md).

## v0.2.174 — Weather history comparisons and navigation/recording layout

- **Remember the page in the sidebar:** After a refresh, the sidebar now scrolls its own navigation area enough to keep the restored active page (for example Weather Station) visible. The fix also applies when reopening the compact navigation drawer, including the planned 7-inch touchscreen layout, without scrolling the entire page or changing the remembered page choice.
- **Weather dashboard order:** The temperature, wind, humidity and rainfall measurement cards are back directly under the Weather Hub summary. **Weather Recording** remains on the Dashboard but is now below these measurements and their provenance note, as requested. Start/Stop, recorded source selection, intervals and saved sessions work as before.
- **Compare saved history:** Weather Station → History has a new opt-in **Compare this period** checkbox. For any supported weather metric it compares the selected 24-hour, 7-day, 30-day or 1-year period with the immediately preceding equal period, displaying both averages, minimums, maximums, sample counts and average difference. Comparisons include only saved, non-null measurements; they make no network/sensor requests and do not fabricate prior readings. Recorded rainfall here means amount per observation, not an accumulated daily total. See [v0.2.174 verification](docs/releases/100-199/RELEASE_0.2.174_TESTS.md).

## v0.2.173 — User-started weather recording and local session history

- **Start / Stop recording:** Weather Station → Dashboard now offers opt-in interval-based recording of an exact private-LAN Ecowitt gateway or a specifically identified OpenRF Weather Serial v1 USB sensor. Intervals are 1, 2, 5, 10 or 15 minutes. Nothing starts merely by opening Weather, and nothing resumes after a restart. Recording is bounded to 72 hours or 5,000 saved readings per session; three consecutive read failures stop the session.
- **Source honesty:** Ecowitt remains gateway-reported and not independently freshness-verified. For USB recording, unknown-age, stale and clock-skewed samples are skipped instead of automatically stored; repeated device UTC times are skipped too. OpenRF still guards USB ports used by Meshtastic, MeshCore and Reticulum. This feature does not automatically activate rtl_433/SDR listening; that continues as a deliberate bounded one-shot operation.
- **Persistent history:** Weather Station → History includes saved recording sessions with UTC start/end times, source, interval, saved/skipped/error counts and stop reason. The per-reading session ID is included in SQLite and CSV exports; existing observation history is retained. Conservative limits prevent unbounded unattended growth, and the recorder performs no online upload.
- **Validation and setup:** See [v0.2.173 verification and install instructions](docs/releases/100-199/RELEASE_0.2.173_TESTS.md). No live weather hardware, USB bridge firmware, Raspberry Pi touchscreen or post-push GitHub Actions result is claimed verified by local simulated tests.

## v0.2.172 — User-controlled USB weather sensors and ESP32 example

- **Wired weather adapters:** In **Weather Station → Stations & Sensors → Wired weather sensors · USB / ESP32**, refresh the read-only Linux `/dev/ttyACM*` and `/dev/ttyUSB*` list, select a port, **Probe selected bridge**, then **Read one snapshot**. A successful `openrf.weather.serial.v1` handshake is protocol compatibility, not certified hardware identity. Other USB/weather brands will need an adapter or matching bridge firmware—plugging an unknown device in does not automatically connect it or record readings.
- **Honest, selective archiving:** A weather bridge can report up to 16 identified measurements (temperature, humidity, pressure, wind, gusts, wind direction, rain interval/rate, UV and solar, only if actually supported). Each captured record shows its device-reported hardware/sensor identity, SI units, host UTC receipt and optional measurement age. **STALE** readings older than 120 seconds and missing/clock-skewed device timestamps are explicitly labeled. Select a station and tap **Save this reading**; no background polling, automatic uploads, radio transmission, scanner crossover or unattended saving.
- **Hardware reference:** Optional experimental `firmware/esp32-s3-weather-bme280-v1/` uses an ESP32-S3 and BME280 over I2C to provide *only* temperature/humidity/pressure through USB; requires separate Arduino-ESP32 3.x and Adafruit BME280 Library installation and physical wiring. **Firmware compilation, actual USB communication, sensor values and 7-inch Pi touchscreen behavior remain untested.** The main app runs without any board or Arduino package, on WSL/Pi/Linux Python stdlib.
- **Protection and history:** No weather bridge action touches USB ports currently used by Meshtastic, MeshCore or Reticulum RNodes, and active OpenRF serial exchanges are exclusive. A new SQLite migration preserves weather history and adds per-sample source/timing/freshness metadata to CSV. The GitHub CI v0.2.169 stale version assertions are fixed by dynamic checks. Details and instructions: [v0.2.172 verification](docs/releases/100-199/RELEASE_0.2.172_TESTS.md).

## v0.2.171 — Wireless weather sensors through opt-in RTL-SDR

- **Decode real compatible wireless sensors on request:** In **Weather Station → Stations & Sensors → Wireless weather sensors · RTL-SDR**, choose a local station, 433.92/868.3/915 MHz band and 10–30-second window. **Listen** starts an optional `rtl_433` subprocess for that bounded session, **Stop** can end it early, **Refresh receiver status** checks availability/results, and **Save this sensor** archives only a selected decoded weather candidate. Supported weather fields vary by decoder and model; OpenRF does not know whether any specific purchased sensor is compatible until it is actually observed.
- **Hardware/software:** Requires a compatible USB RTL-SDR receiver visible **inside Linux**, antenna appropriate for the sensor's band and an installed `rtl_433` executable. The base OpenRF application still runs without either. WSL USB passthrough and Pi permissions need real hardware testing. `rtl_433` receives but does not transmit; OpenRF does not poll or automatically start the dongle and blocks overlapping OpenRF radio/spectrum jobs.
- **Accurate provenance:** Each archive entry is `RTL433_RECEIVER_REPORTED` with the decoder's model/ID/channel, Linux SDR index/frequency, and **OpenRF listening-window UTC** (not an authenticated device packet time). Source identity, battery flag, measurements, calibration and packet freshness remain **UNVERIFIED**. `rain_rate_mm_h` can be charted and exported independently of rainfall during an interval; `rtl_433`'s accumulated `rain_mm` is not mislabeled as interval rainfall. One user action saves one selected observation; there is no background stream or automatic alerts.
- **History retained:** Previous local weather records, sidebar layout, Meshtastic/MeshCore/Reticulum independence, gateway/WeeWX adapters, icon art and all prior controls remain in this complete release. See [v0.2.171 test and installation instructions](docs/releases/100-199/RELEASE_0.2.171_TESTS.md).

## v0.2.170 — Sidebar order, local weather adapters and cleaned site icon

- **Requested sidebar sequence:** Overview, expandable **Messages** (Meshtastic / Reticulum / MeshCore), Map, Emergency, Analysis, Signal Viewer, Radio Receiver, Ham Radio, Sessions, Hardware, Web Browser, Weather Station, Trips & Maps, Saved. App Settings remains in the separate footer; the existing Map startup page remains unchanged.
- **Real Ecowitt local HTTP input:** Under **Weather Station → Stations & Sensors**, choose a saved station, type a private-LAN IPv4 address, then tap **Read once · preview only** or **Read once & save**. Uses Ecowitt's published `GET /get_livedata_info` API for a single outbound HTTP/JSON request with a three-second timeout and 64 KiB limit, no redirects or DNS lookup. Supported outdoor temperature, humidity, wind speed/gust/direction, pressure, UV and solar irradiance are normalized to SI. Records are clearly tagged **ECOWITT_GATEWAY_REPORTED**, gateway IP, and OpenRF receipt UTC; physical sensor identity/accuracy and actual measurement time are unverified. No auto-connect, background polling, RF transmit, unsolicited LAN discovery or internet dependency.
- **WeeWX history import:** Select a local WeeWX archive CSV with `dateTime`, `usUnits` and supported measurement fields. Unit systems US (1), METRIC (16) and METRICWX (17) convert to OpenRF's SI history, including *interval* rain. The import is capped at 500 rows / 160 kB and labeled **IMPORTED_HISTORICAL**, not a live receiver. Existing manual and generic CSV inputs remain supported. The weather SQLite schema migrates old records without discarding them.
- **Cleaned main site icon:** Removed the bright corner/edge artifacts from the supplied OpenRF icon, kept the navy tile's **rounded-square silhouette**, and made only its four outside corners **transparent (PNG alpha)**. Updated its 32px favicon, 180px Apple touch, 192px web-app and 512px desktop/PWA variants. The tower/radio-wave mark and dark-teal color scheme remain.
- **Hardware testing remains outstanding:** Ecowitt firmware/model differences, WSL LAN routing, a physical Raspberry Pi display and real weather sensor accuracy have not been verified. **No other automatic weather drivers** (including USB, `rtl_433`, WeeWX service or ESP32) are connected. See [v0.2.170 test and install instructions](docs/releases/100-199/RELEASE_0.2.170_TESTS.md).

## v0.2.169 — Hardware tabs, readable card spacing and ZIP compatibility

- **Hardware organization:** Four touchscreen-friendly tabs under **Hardware**: **Dashboard** (connection overview and capability summary), **Radios & Networks** (Meshtastic/Reticulum status, Wi-Fi hotspot and HaLow), **USB & Sensors** (Linux device inventory, sensor registry and explicit USB sensor controls), and **System** (readiness checklist and operating environment). Existing controls, handlers and drafts are moved to their tabs rather than recreated. Tab switching never probes or connects a radio.
- **Consistent card gaps:** Added 16px separation between the Baofeng channel list and Radio Tools on Ham Radio, between Current Field Survey and Saved Investigation History (and the following cards) on Sessions, and between panels in every Hardware tab. Other page layouts are deliberately unchanged.
- **Reliable release delivery:** This full bundle is packaged in standard ZIP32/Deflate form without extra ZIP extensions, with its manifest and every archived file verified. The user-reported v0.2.168(1) PowerShell `Central Directory corrupt` error was observed **on the user's downloaded copy**, not reproduced against the supplied source archive; a truncated or otherwise damaged download remains possible. Use an explicit `-ZipPath` to select the new ZIP and compare the downloaded byte count/checksum if the issue recurs. See [v0.2.169 verification and installer checks](docs/releases/100-199/RELEASE_0.2.169_TESTS.md).

## v0.2.168 — Universal weather hub foundation (manual and historical)

- **Weather Station sidebar:** New offline **Dashboard**, **Stations & Sensors**, and **History** views for named permanent-home or portable-field weather stations. The dashboard uses the OpenRF style and shows temperature, wind, humidity and interval rainfall only when there are genuine saved measurements; otherwise it shows dashes and **NO LIVE SENSOR**.
- **Working local weather archive:** Create named stations, save explicitly entered **MANUAL** readings (°F, mph and inches are converted to canonical SI values), and import bounded local UTF-8 CSV measurements as **IMPORTED_HISTORICAL**. Local SQLite records preserve station, observed UTC, recorded UTC, provenance and units; history includes an offline trend chart, a readable table, date filters and capped CSV export. Existing OpenRF data and messaging controls remain intact.
- **No fake hardware:** There are **no active weather adapters yet**; this release does not connect Wi-Fi stations, search RF frequencies, listen to SDR, poll sensor endpoints or receive automatic live data. Compatible Ecowitt local gateways, WeeWX archives, `rtl_433` sensors and USB/ESP32 sensors are adapter candidates for later hardware-tested patches. The first release is testable with user-entered readings or an explicitly selected historical file, not simulated live weather. See [v0.2.168 testing and format details](docs/releases/100-199/RELEASE_0.2.168_TESTS.md).

## v0.2.167 — Consistent messaging tabs

- **Clear names:** The existing **Mesh messages** sidebar item and unread/header labels now say **Meshtastic**, distinct from **MeshCore** and **Reticulum**. Existing internal page IDs, APIs, and saved message history are unchanged.
- **Shared layout:** **Messages → Meshtastic** and **Messages → MeshCore** now each offer **Dashboard**, **Inbox**, and **Contacts** tabs, styled like Reticulum. Dashboard holds manual USB connections and radio status; Inbox holds messages and the original compose controls; Contacts holds Meshtastic's saved-node directory or MeshCore's actual radio contacts. Selecting a contact opens its existing Inbox conversation. Reticulum retains **Dashboard, Inbox, Contacts, Files**—the other protocols do not gain fictitious file transfer.
- **No new radio behavior:** Tabs reorganize existing live controls without connecting, transmitting, forwarding or changing the transport. Unread counts also appear on Inbox tabs. Hardware-specific send/ACK semantics and privacy behavior remain as in v0.2.166. See [v0.2.167 verification and manual checks](docs/releases/100-199/RELEASE_0.2.167_TESTS.md).

## v0.2.166 — MeshCore USB Companion messaging (hardware test pending)

- **Third messaging system:** Open **Messages → MeshCore** to view read-only Linux USB candidates, manually Connect/Disconnect a Companion-radio serial port, refresh its actual contacts, and exchange direct text with a selected radio contact. Messages show oldest at the top and newest at the bottom; a conversation opens at the latest text and follows only while near the bottom. Unread messages are marked read explicitly.
- **Honest delivery and privacy:** MeshCore radio submission and a matching network ACK are distinct; neither means a person read it. No broadcast, automatic announce, forwarding to Meshtastic/LXMF, or automatic connection. Text stays in bounded session memory, not SQLite. USB ownership checks reject conflicts with running Meshtastic and Reticulum RNodes. The three inboxes remain independent.
- **Optional Python package:** In the **same Linux/WSL/Pi Python environment used by OpenRF**, install the official SDK with `python3 -m pip install meshcore` (internet required *for installation only*, not for messaging). If using a virtualenv, run its `python -m pip install meshcore`. The main app continues working without this dependency. On WSL, USB serial ports need Linux passthrough; a visible port is only a candidate and must have suitable MeshCore **Companion** firmware, not Meshtastic/RNode firmware. Restart the backend after optional package installation.
- **Testing:** The new MeshCore integration was tested with simulated SDK events and fake USB bridges, plus HTTP/JavaScript tests; real MeshCore radios, USB permissions, Pi hardware, ACK latency and network range are **not verified**. See [v0.2.166 verification and field checks](docs/releases/100-199/RELEASE_0.2.166_TESTS.md).

## v0.2.165 — Reticulum messages like a chat, with receipt updates

- **Latest at the bottom:** Both Reticulum and Meshtastic conversations now sort oldest-to-newest by their reported UTC timestamps, not by database insertion order. Opening a Reticulum thread, switching to Inbox or opening Mesh messages shows the latest message; new messages keep the view at the bottom if you were already there, but won't yank you away from older texts while reading.
- **Actual LXMF delivery statuses:** Outgoing messages register real LXMF delivery/failure callbacks. When the sending device receives an LXMF delivery confirmation, its message bubble changes from **Queued** to **Delivered**; confirmed failures show **Delivery failed**. The optional local message history retains these later state changes without replacing a confirmed receipt with an old queue record. Existing v0.2.164 queued records cannot be verified retroactively.
- **Independent future MeshCore support:** MeshCore is a separate future transport, not silently added to the existing Meshtastic/Reticulum connections. A dedicated compatible LoRa companion radio (USB serial preferred) is the intended Raspberry Pi path; no MeshCore firmware or driver is bundled yet. See [MeshCore integration plan](docs/MESHCORE_INTEGRATION_PLAN.md) and [release checks](docs/releases/100-199/RELEASE_0.2.165_TESTS.md).

## v0.2.164 — Reticulum Dashboard connections and working send feedback

- **Connections consolidated:** Messages → Reticulum now has **Dashboard, Inbox, Contacts, Files**. TCP listener/peer, optional HaLow, RNode and diagnostics are grouped in collapsible **Connection settings** on the Dashboard. The main Enable/Disable control and LXMF address stay in easy reach; opening the sections never starts a radio or LAN listener.
- **Reticulum stamp subprocess fix:** The optional RNS/LXMF worker is an explicitly managed **non-daemon** child. Newer RNS builds spawn their own helpers to stamp path requests; Python forbids those subprocesses when the parent is daemonic. OpenRF still requests a graceful stop and reaps its own worker at shutdown.
- **Send status beside Send:** Inbox now displays whether the local worker is processing a request, searching for a route (**NOT SENT**), queuing with LXMF (**NOT DELIVERED**), or returning an error. A local HTTP `202` alone does **not** prove a recipient received a message. Dashboard also identifies missing `rns`/`lxmf` packages and the exact server interpreter for startup troubleshooting. See [v0.2.164 release checks](docs/releases/100-199/RELEASE_0.2.164_TESTS.md).

## v0.2.163 — Reticulum tabs fixed and inbox simplified

- **Working navigation:** The previous patch bundled `reticulum-tabs.js` but the local server returned HTTP 404 for it. The backend now serves the file, so tab clicks actually switch panels. An automated HTTP test checks that **every JavaScript resource referenced by the main page is served**, rather than trusting HTML and mock-DOM tests alone. This also fixes the previously blocked `camera_alerts.js` script.
- **Dashboard first:** **Messages → Reticulum** now opens **Dashboard**, followed by **Inbox**, **Contacts**, **Connections** and **Files**. Dashboard keeps the Reticulum enable/stop controls, status, address, manual announcement and private history settings. The uncluttered Inbox focuses on the conversation list, message thread, voice note and attachment composer; Contacts has its own tab. Connections keeps TCP, HaLow and RNode setup. **Nearby Bluetooth file sharing is under Files**, next to Reticulum file transfer, even when Reticulum is off.
- **Contact actions continue working:** From a message, **Save recipient** opens Contacts; **Message** from a saved contact opens the Inbox thread. Tabs use accessible buttons with keyboard arrows, don't reset message drafts, and don't themselves force page scrolling. No LXST, voice call, database migration or new permission was added. See [v0.2.163 release checks](docs/releases/100-199/RELEASE_0.2.163_TESTS.md).

## v0.2.162 — Reticulum Inbox, Dashboard, Connections and Files tabs

- **Messages → Reticulum now opens on Inbox.** Conversations and voice-note composition appear immediately without scrolling past radio/network settings. Four separate tabs group **Inbox**, **Dashboard**, **Connections** and **Files**. The Reticulum unread count is also shown on the Inbox tab. Tabs work with keyboard arrow/Home/End keys and switch without hash navigation or automatic page scrolling.
- **Existing features are preserved.** Dashboard provides the Reticulum service status, enable/stop controls, shareable LXMF address and manual announce; Connections holds TCP listeners/peers, HaLow, RNode and diagnostics; Files combines Reticulum Resource and nearby Bluetooth Classic. Contacts and privacy history stay under Inbox. Every original control is moved to its tab at startup rather than recreated, retaining its bound events and working forms.
- **Calling intentionally deferred:** No LXST code or optional library has been installed, copied or bundled. The existing short, manually sent LXMF voice notes remain available. Real-time calling still needs an appropriately licensed implementation and two-device audio/radio testing. No backend, database schema, BLE/radio behavior or required dependency was changed. See [v0.2.162 release checks](docs/releases/100-199/RELEASE_0.2.162_TESTS.md).

## v0.2.161 — Nearby Bluetooth files (Phase 3 initial)

- **Nearby files, without Wi-Fi:** Open **Messages → Reticulum → Nearby Bluetooth file sharing**. This separate section does **not** require Reticulum/LXMF or internet: it uses a direct OpenRF-to-OpenRF **Bluetooth Classic RFCOMM channel 22**. Two Linux devices must first be paired **and trusted** through their OS Bluetooth settings. Display the local adapter address, enter the exact other-device address, then explicitly open a **five-minute, one-file** receive window or choose and confirm a send. No automatic scan, pairing, background listener or unsolicited file saving.
- **Integrity and bounded transfers:** Send one file between **1 byte and 2 MiB** with progress/cancel status. The transport insists on Linux `BT_SECURITY_HIGH` (authenticated/encrypted link), refuses unsupported adapters instead of weakening security, and verifies SHA-256 on the receiver before offering an explicit **Download**. The sender shows **ACKNOWLEDGED** only after the receiver confirms matching bytes; it still cannot establish that a person opened them. Received bytes are held in private session memory until explicitly downloaded, discarded or the OpenRF service ends. Transfers are **not** resumed after interruption.
- **Hardware limits:** This is an application-specific OpenRF peer protocol, **not** standard OBEX phone sending, BLE advertisement transfer, or universal Bluetooth file interoperability. It needs a Linux Bluetooth Classic-capable adapter, BlueZ `bluetoothctl`, and a Python build exposing RFCOMM sockets. WSL/Windows may not expose an adapter; those states are reported honestly. Tests simulate a paired link; a real Raspberry Pi pair and RF transfer are **not yet verified**. See [Bluetooth Pi setup](docs/BLUETOOTH_FILE_SHARING.md) and [v0.2.161 verification](docs/releases/100-199/RELEASE_0.2.161_TESTS.md).

## v0.2.160 — Short voice messages (Phase 2)

- **Record in Reticulum chat:** In **Messages → Reticulum**, choose a destination, enable messaging, and press **Record voice note**. Microphone capture starts only after this action and the browser/device grants permission. Stop manually or let the 20-second limit stop it. Preview the recorded audio locally, then deliberately press **Send**. Recording, stopping or previewing does **not** transmit anything. **Discard** and leaving Messages during recording stop microphone capture. Text may accompany one voice note.
- **Compact, bounded attachment:** Voice notes use the existing encrypted LXMF `FIELD_FILE_ATTACHMENTS` path with a strict **128 KiB** maximum and a requested 24 kb/s recording bitrate. Depending on the browser's supported recorder, the resulting container may be WebM/Opus, Ogg/Opus or MP4; actual bitrate and peer codec playback vary. OpenRF identifies received audio by verified file bytes and supplies manual playback, never autoplay. A recording exceeding the cap must be shortened before sending; there is no silent transcoding or background upload.
- **Electron microphone gate:** The optional native Linux shell allows a short-lived, audio-only permission request only from the trusted local OpenRF page after pressing Record. Embedded external browser tabs cannot request the microphone through this gate. Capture remains an opt-in hardware/browser feature and is not verified on Raspberry Pi. Peer delivery and playback are not guaranteed by queueing a send; real-time calls, Bluetooth transfer and voice transcription are still future work. See [v0.2.160 verification](docs/releases/100-199/RELEASE_0.2.160_TESTS.md).

## v0.2.159 — Larger peer file transfers (Phase 1B)

- **Reticulum → Peer file transfer:** Open the collapsible section under your LXMF address after choosing **Enable LAN messaging**. A separate OpenRF **file address** is shown. The receiver selects **Announce file address**, shares those 32 hex characters with the sender, and deliberately selects **Receive next file (5 min)**. The sender enters the receiver's *file address* (not LXMF address), chooses one file of 1 byte–2 MiB, and confirms **Send file to peer**. An unknown path produces **PATH REQUESTED NOT SENT**; retry after both peers can find each other. Nothing transmits merely by opening the panel.
- **Progress and consent:** A Reticulum `RNS.Resource` is sent only after an encrypted Link connects, with the transfer status, reported progress, and a **Cancel** control. A five-minute receive window accepts one offer, subject to a strict size bound, and then automatically closes. Anyone who knows the file address can attempt to send during the armed window; use it with trusted peers only. Receiver verifies sender-declared SHA-256 and file metadata before making an explicit **Download** action available. Files live in a capped temporary session buffer, not in SQLite; Reticulum itself may use internal temporary file spooling.
- **Distinct from LXMF:** Existing Sideband-compatible 128 KiB LXMF attachments still work in chat. The new file transfer requires another OpenRF installation that understands this protocol; a Sideband LXMF contact's address cannot automatically act as a `openrf.files` endpoint. Reticulum link completion is **not** proof a person opened the downloaded file. No transfer resume, unknown peer authentication, Meshtastic file support, Bluetooth transfer, voice memo or live call yet. On slow LoRa/RNode links, 2 MiB may be impractical. See [v0.2.159 verification](docs/releases/100-199/RELEASE_0.2.159_TESTS.md).

## v0.2.158 — Reticulum photo and file message attachments (Phase 1)

- **Message attachments:** Reticulum conversations now have a one-file picker, clear button and a local preview for selected PNG/JPEG/WebP images. Files up to **128 KiB** can be attached to an LXMF message, with or without text. Other file types (including small PDFs) travel as Sideband-compatible LXMF file attachments; valid image bytes use the native LXMF image field. Send still requires explicit user action and a known destination path.
- **Received files:** Valid-signed LXMF messages can show image thumbnails or a download link. Untrusted bytes never become HTML. File content stays **in memory only during the active Reticulum session**, bounded by 4 MiB total, and is not saved by the optional message history setting. Click Download to explicitly save a copy. History saves only text and filename/size metadata; after restart links show as expired. Radio queue acceptance is never labeled as confirmed recipient delivery.
- **Safety and scope:** This first phase uses the LXMF message attachment format, **not** unlimited-size Reticulum Resource/rncp transfers. Oversized, malformed, path-like or suspicious names are rejected; larger files and voice messages are next phases. No extra background network activity, geolocation, camera access or new required Python dependency. See [v0.2.158 release checks](docs/releases/100-199/RELEASE_0.2.158_TESTS.md).

## v0.2.157 — Linux installer and optional Raspberry Pi startup

- **Installable Linux desktop shell:** Buildable architecture-specific Debian packages bundle Electron/Chromium, OpenRF's Python server source, its static interface and desktop icon. At runtime the host needs Python 3.11+ and standard Linux GUI libraries, but not Node/npm; source ZIP installation and browser-only `localhost:8765` remain supported.
- **Opt-in Pi touchscreen kiosk:** A small stdlib-only helper adds or removes one explicitly marked OpenRF line in the signed-in desktop user's `labwc` autostart. Nothing enables kiosk mode during package installation, and unrelated desktop startup commands stay intact. The installed OpenRF launcher also accepts `--openrf-kiosk` for manual fullscreen testing.
- **Installer integrity:** Packaging metadata specifies OS dependencies, and regression checks cover opt-in startup, marker corruption, launcher validation and package contents. A package build is not a physical Raspberry Pi install test; verify ARM64 graphics, input, geolocation and boot behavior on real hardware before relying on it. See [Linux installer instructions](docs/NATIVE_BROWSER_PI.md) and [release checks](docs/releases/100-199/RELEASE_0.2.157_TESTS.md).

## v0.2.156 — reliable sidebar Map icon

- **Map sidebar icon:** Replaced a Unicode symbol that appeared as an empty rectangle in Electron with a built-in folded-map SVG. It inherits the same active/idle color as the rest of the menu and needs no icon font or additional network assets. All other menus, mapping, routing and browser behavior remain unchanged. See [v0.2.156 release checks](docs/releases/100-199/RELEASE_0.2.156_TESTS.md).

## v0.2.155 — Electron shell efficiency and measurement

- **In-window browser retained:** The native Chromium browser continues to live inside OpenRF, with no extra browser window or kiosk launcher. On tab changes or leaving the Browser page, Electron now explicitly hides inactive `WebContentsView`s and enables normal background timer/animation throttling. Live tabs keep their history and loaded pages; reopening a tab does not automatically navigate again.
- **No duplicate native shell:** A second Electron launch brings the existing app window forward instead of starting a duplicate backend/Chromium window. Embedded tab rendering failures now show an actionable reload/close message without restarting OpenRF.
- **Read-only resources:** App Settings in Electron now shows on-demand process working-set totals, available OS memory, Chromium process count, tab count and sampled CPU. Measurements are approximate, not unique RAM usage; Python backend usage is separate. Plain localhost browser sessions remain unchanged and do not display this native-only panel. See [v0.2.155 release verification](docs/releases/100-199/RELEASE_0.2.155_TESTS.md).

## v0.2.154 — continuous map panning, quiet fallback and honest location status

- **Map stays filled while panning:** The WebGL-free raster renderer now repeats ordinary image tiles at the world boundary using separate display elements and clamps vertical movement at the Web Mercator polar edges. Dragging the zoomed-out USGS map should pan across continuous images instead of sliding the entire image away to reveal a grid.
- **No persistent fallback card:** After any online USGS or offline raster tile actually loads, the explanatory map-source card disappears. A source that has not loaded retains the helpful retry/selection choices. Map → Layers still switches Default / Satellite / Topographic in raster mode.
- **Map location feedback:** Tapping recenter shows the actual request/result on the map for 10 seconds. In Electron, OpenRF no longer automatically asks for browser location on startup. A manual recenter checks local gpsd directly if Electron has no browser geolocation provider; otherwise it tries browser geolocation first and may fall back to one consent-gated local GNSS read. Only fresh, accuracy-reported receiver data can move the map. A missing fix is identified and no coordinates are invented or stored. Firefox web mode continues using its normal browser permission behavior. Electron's optional location provider is not automatically configured, and WSL cannot be assumed to access Windows location hardware. See [v0.2.154 release verification](docs/releases/100-199/RELEASE_0.2.154_TESTS.md).
- **Clarifying Electron's role:** The Python backend and local web UI run independently in a normal browser. Electron is an optional Chromium desktop wrapper for full in-window browsing, eventual Linux application packaging, and kiosk tests—not required for using OpenRF on localhost. See [native browser details](docs/NATIVE_BROWSER_PI.md).

## v0.2.153 — WSL/Electron map fallback and compact sidebar

- **Readable sidebar on desktop Electron:** The workspace links now use 14px labels, matching App Settings, and stay on one line at the 1280×800 test layout. Icons keep their own sizing and the touch targets remain full-height. This fixes inherited 18px label styling that wrapped Signal Viewer and Radio Receiver.
- **Usable raster maps without WebGL:** If Chromium/WSLg cannot create a MapLibre WebGL context, the map's fallback panel now offers **Topo · online**, **Satellite · online**, and **Offline/grid**. The online choices draw USGS image tiles directly with normal browser images; no WebGL renderer is needed. Selection is remembered and can be switched directly in fallback without retrying broken graphics. The default and offline raster choices make no new external tile requests; locally installed *vector* tiles still require WebGL, while operator-installed *raster* MBTiles work offline. Choose a source again to retry failed tiles.
- **Honest limitations:** Online USGS imagery requires connectivity and U.S. coverage, while offline vector tiles do not magically become raster. This is a source-tested fallback, not a confirmed WSLg GPU repair or a Raspberry Pi hardware test. See [v0.2.153 verification](docs/releases/100-199/RELEASE_0.2.153_TESTS.md).

## v0.2.152 — Wi-Fi quick access and Linux desktop installer groundwork

- **Wi-Fi icon beside Messages:** On all OpenRF pages, tap the new Wi-Fi symbol in the header to see the Linux device's NetworkManager connection, manually list nearby named networks, and explicitly connect to a chosen open or WPA-personal network. No background scans or connection attempts; WSL without a Linux Wi-Fi interface clearly says unsupported. Enterprise/EAP, WEP and hidden SSIDs remain system-settings tasks. Passwords go to `nmcli --ask` on stdin, are cleared from the form, and are not saved to OpenRF. NetworkManager may save the device connection per OS policy. Connection success does not independently verify internet access.
- **Electron starts OpenRF:** The optional Linux/WSL desktop shell now checks loopback `/api/health`. If OpenRF v0.2.152 is already running, it attaches without stopping that service. Otherwise it launches `python3 -m openrf` with bundled/source Python modules, and on shell quit stops only its own child. A conflicting older server produces an error rather than attaching to the wrong version. Python handles an owned SIGTERM with graceful HTTP server shutdown. This is a source-tested launcher, not yet a Raspberry Pi hardware-verified service.
- **`.deb` build preparation:** `tools/openrf-electron/package.json` now describes architecture-specific `x64` and `arm64` Debian package builds with the OpenRF app source, icon and Chromium shell included as resources. A distributable `.deb` is **not part of this source ZIP** and has not been installed/validated on Raspberry Pi. Build-time Electron/electron-builder still need to be downloaded, and final package dependencies must be verified. See [native shell and package setup](docs/NATIVE_BROWSER_PI.md) and [v0.2.152 release checks](docs/releases/100-199/RELEASE_0.2.152_TESTS.md).

## v0.2.151 — Live browser tabs, optional Chromium shell, and Saved Trips & Maps

- **Browser tabs now stay loaded:** The browser workspace keeps a separate live, sandboxed iframe for each tab, so switching tabs or navigating to a different OpenRF page no longer forces you to press Go again. Closing a tab stops that page. After restarting OpenRF, saved addresses/bookmarks still restore without silently reconnecting to websites.
- **Cleaner browser toolbar:** Back, Forward, Refresh and Home now use the same Font Awesome Free solid SVG style already used for OpenRF's navigation mode icons, bundled inline so the controls work offline.
- **Optional full in-window Chromium shell for Linux/Pi:** New `tools/openrf-electron/` contains a deliberately optional Electron (Chromium) launcher. With a separately installed Electron binary, it opens the local OpenRF UI in a locked-down window and renders websites in sandboxed, independent `WebContentsView` surfaces inside OpenRF's browser area. Sites that block iframe preview can load normally; navigation inside the external site is reflected in the address bar. External views have no Node bridge, localhost access, sensor permissions or persistent cookies. **The Electron dependency is not bundled or installed automatically**, and the Pi GPU, touch input and actual site behavior are **not yet hardware-tested**. [Pi shell setup](docs/NATIVE_BROWSER_PI.md).
- **Trips & Maps sidebar page:** Read-only catalog of all installed raster MBTiles, including trip-corridor, downloaded region, derived subset, and imported packages; show declared bounds, zooms, local disk sizes, sources and available package-reported tile counts. Saved area plans are listed separately from installed imagery. Filter, refresh, use a package on Map, view a saved region, and optionally remove individual packages or plans using exact-name confirmation plus a second confirmation. The currently active offline basemap must be switched off before removing it. No batch purge, automatic GPS, online tile request or navigation-history modification.
- **Accuracy:** Package bounds and origin are read from package metadata, not independently verified geographic coverage. Route rasters do not supply road/trail routing graphs, numerical elevation, or reliable GNSS fixes. See [v0.2.151 release checks](docs/releases/100-199/RELEASE_0.2.151_TESTS.md).

## v0.2.150 — Optional internet browser workspace

- **Web Browser sidebar page:** When internet access is available, open the new optional browser workspace. Enter a public website address or search phrase, use up to eight address tabs, Back/Forward/Reload/Home, and save up to 24 bookmarks. These addresses and bookmarks persist only in the local browser profile; there is no sign-in, external sync, or OpenRF database migration. No website is contacted merely by opening OpenRF, visiting the browser page, or restoring saved tabs.
- **Isolated site preview + full browser:** **Go** attempts a restricted HTTPS preview *only for sites that permit embedding*. Sites with frame restrictions, interactive logins, and downloads generally need **Full browser**, which opens the requested site in a normal separate browser tab. This is an intentionally limited browser workspace, **not yet a full embedded Chromium/WebView**. Back/Forward tracks the addresses entered in OpenRF, not clicks inside an embedded website. See [v0.2.150 verification](docs/releases/100-199/RELEASE_0.2.150_TESTS.md).
- **Safety and offline behavior:** Only explicitly entered public HTTP(S) website names or user-initiated searches are allowed; localhost, private numeric/device addresses, filesystem and script schemes are refused. The OpenRF server does **not** proxy external websites. Its loopback Host guard, response protections, RF data privacy, map tools and offline workflows remain in place. The network label reflects the browser's reported online/offline state, not a verified Wi-Fi/internet connection. On Raspberry Pi, a future native Chromium kiosk integration will be needed for full in-window browsing.

## v0.2.149 — Download a private map corridor for a planned trip

- **Map directions → Download map for this trip:** After planning an actual local walking or driving route, expand this new section to choose **USGS Topographic** or **USGS Satellite**, a **½ / 1 / 2-mile** buffer on each side, and Compact/Standard/Detailed raster zoom. **Estimate trip map** calculates bounded XYZ tile slots entirely on the local server, with illustrative disk-size range. No external requests or current-position permission occur during preview. A route change invalidates the estimate.
- **Operator-confirmed download:** Name a new local map package, approve the USGS tile requests explicitly and choose **Download trip map**. Only the selected route-corridor tile areas are requested from fixed USGS services; a bounded background job publishes an offline MBTiles map only after every planned tile arrives. Cancelled, interrupted or incomplete jobs cannot publish a partially usable route pack. The cap is **384 tiles, 128 MiB, 300 seconds**, with manual cancel/progress. Completed packages appear in the existing Layers → Offline maps selector and retain USGS/OSM attribution. Existing saved maps, RF data, route histories and installed vector tiles remain untouched.
- **Key distinctions:** The default worldwide OpenFreeMap style is not silently bulk-downloaded; this release's new online trip packages use USGS imagery/topography. An installed regional OpenRF vector map remains available separately. A raster map pack is **not** Valhalla road/trail graph coverage, reliable GPS, guaranteed continuous ground access or numerical HGT elevation. See [v0.2.149 verification](docs/releases/100-199/RELEASE_0.2.149_TESTS.md).

## v0.2.148 — Local route tile sampling and transparent SOS radio handoff

- **Route-specific offline tiles:** After planning a local driving or walking route, open **Offline tiles along this route** in the directions panel and choose **Check offline map tiles**. OpenRF checks 13 evenly spaced points against real installed regional vector and private MBTiles raster tiles, grouped by basemap and zoom. It uses only the local OpenRF API, without requesting GPS or downloading any missing tiles. This is a *sample test*, not continuous route coverage certification; the separate road graph, access, weather and GNSS accuracy require their own checks.
- **Remembered basemap:** Map → Layers → **Default / Satellite / Topographic** now remembers the last explicitly selected choice in this browser across reloads and app restarts. Manually changing to Default or offline/raster mode also updates the preference. Restored Satellite/Topographic views use the online USGS service and can send new viewed-area tile requests when you reopen OpenRF; offline downloaded tiles remain separate.
- **Emergency SOS:** The **Save UNSENT draft** action remains local-only. A second **Save & prepare radio send** button saves the draft, selects it in **Emergency → Radio & Messages → Emergency radio handoff**, and puts the recipient/address and outgoing-text controls in reach. Nothing transmits automatically. A configured Meshtastic or Reticulum link, known specific recipient and an additional explicit operator confirmation are required for any attempt. Radio submission is not a 911 call and never proves rescue delivery.
- No required library, private map upload, automatic emergency broadcast, database schema migration or new online dependency. See [v0.2.148 verification](docs/releases/100-199/RELEASE_0.2.148_TESTS.md).

## v0.2.147 — App Settings, honest device storage and field readiness

- **Separate App Settings page:** A dedicated **App Settings** button now sits near the bottom of the left sidebar, apart from Map Settings. It opens its own full-width workspace and works with the existing drawer/sidebar navigation. Its selection is remembered within the browser session, just like the other pages.
- **Read-only device storage:** Settings shows **Free / Used / Total** space and a progress bar for the **filesystem containing OpenRF's local database** (which normally also holds its local maps). OpenRF reads Linux filesystem metadata; it does not scan files, delete anything or upload usage. **WSL may report the Windows drive** rather than a future Pi SD card. A space warning appears below 1 GiB free or 10% free; unavailable readings stay **—**, never 0.
- **Offline field readiness:** A manual **Check field readiness** action displays separate checks for local Valhalla, offline visual map packages, imported HGT terrain count, Linux battery report, storage and GPS/route limitations. It makes local, read-only requests only. A responding routing service does **not** prove route coverage or navigability; GPS is **not requested** by this check. Actual field readiness still needs user verification.
- Reuses existing offline navigation checks and power telemetry without extra drivers, new required dependencies, automatic external traffic or SQLite migrations. The bottom-right Map Settings and map tools remain unchanged. See [v0.2.147 verification](docs/releases/100-199/RELEASE_0.2.147_TESTS.md).

## v0.2.146 — Map altitude overlay and sensible sidebar close behavior

- **Map altitude moved:** The same GPS-reported **ALTITUDE / feet** badge now floats near the **lower-right map edge**, directly above the bottom-right settings/add/layers controls. It is no longer in the clock/battery/emergency header. The reading and all existing GPS freshness, accuracy and unknown (`— ft`) checks are unchanged; this is **device altitude**, not offline contour terrain height. The badge stays on the map only, with its source/uncertainty tooltip preserved.
- **Desktop sidebar X removed:** On wide/fine-pointer layouts, including the target **1280×800** 7-inch development layout when using a mouse, the permanent left navigation no longer shows an ineffective close X. At the actual **900px compact breakpoint**, or the existing short/coarse-pointer touchscreen drawer breakpoint, its X remains available to close the drawer. The right-hand map hamburger remains hidden whenever the left sidebar is already visible.
- No new permissions, network requests, saved data changes, required dependencies or database migration. See [v0.2.146 verification](docs/releases/100-199/RELEASE_0.2.146_TESTS.md).

## v0.2.145 — Reliable map alerts, battery gauge, local terrain and emergency shortcuts

- **Emergency → Dashboard:** Four **Quick access** buttons now appear immediately under the Dashboard/SOS/Radio/Plans/Backup tabs, ahead of the statistics and readiness cards. They open the same local drafts/forms as before; nothing is sent automatically.
- **Map warning:** Satellite/Topographic no longer displays a misleading “Map tiles not visible” warning simply because some USGS map tiles are still downloading. A raster warning now needs an actual relevant load error **and no successful tiles**. The existing default-vector map recovery remains intact.
- **Battery:** A compact read-only battery badge lives beside the map clock and altitude. It polls Linux `/sys/class/power_supply` approximately every 30 seconds and shows the kernel-reported percentage only for a single battery with valid capacity. On WSL or Raspberry Pi setups without a compatible battery driver it shows **—**, not a fictitious zero. A tooltip distinguishes charging status and unknown remaining runtime. This does not implement UPS controls, shutdown protection or calibration.
- **Offline numeric terrain:** Under **Map → Layers → Offline maps**, the new **Offline elevation data for routes** section imports an **uncompressed `.hgt` file** such as `N38W121.hgt` (SRTM-compatible signed 16-bit big-endian, 1201² or 3601² samples, 1×1 degree). State the dataset source and verify licensing. Files are installed privately, capped at 32 local tiles and never fetched or uploaded externally. When a walking/driving route is planned, **Route elevation profile → View offline profile** uses cached USGS heights or imports matching HGT heights to draw a numeric terrain profile; missing/void samples remain gaps. **Prepare online** remains explicitly opt-in when local coverage is insufficient. The supplied terrain provenance, datum and accuracy are **not independently verified**. Map contour imagery alone still does not supply numeric heights.
- No automatic downloads, no new required Python dependencies or database migration. See [v0.2.145 verification](docs/releases/100-199/RELEASE_0.2.145_TESTS.md).

## v0.2.144 — Offline topo preparation, terrain profiles and map-header polish

- **Map header:** ALTITUDE now fits the same 44 px height as the clock and contains only a label and feet. A desktop browser location reporting zero (or any height) without reasonable *vertical accuracy* is not interpreted as a reliable GPS altitude; the indicator shows **— ft** until a usable 3D source supplies a fresh height. It does **not** display the contour elevation automatically, which would be a modeled terrain height rather than device altitude. The hamburger appears only when the left sidebar has collapsed into a drawer (at 1280×800 with a mouse, it is hidden).
- **Offline USGS topo:** Under Map → Layers → Offline maps → Offline map files, select/save a geographic area of at most **96 tiles**, give it a new package filename, explicitly approve USGS map-tile requests, and choose **Download topo region**. OpenRF downloads a capped 64 MiB / 150-second region in the background and installs a private, offline raster MBTiles only when complete; cancellation leaves no partial package. Choose the downloaded package to switch to the local offline raster viewer. The ordinary Topographic basemap radio still uses online USGS tiles, and topo imagery does **not** provide numeric elevation samples.
- **Route elevation profile:** Plan walking or driving directions, expand **Route elevation profile** in the directions sheet. **View saved profile** works without internet if that sampled route was prepared earlier. **Prepare online** explicitly sends 13 *sampled route points* to the USGS 3DEP EPQS service and caches modeled terrain-height samples privately, showing feet along the route, including gaps for missing coverage. This is **not** real-time GNSS altitude, a certified survey or an offline DEM for arbitrary new routes.
- Neither feature automatically downloads terrain or sends position data to an external service; both require user action. The ZIP has no new Python dependencies or database migration. See [v0.2.144 verification](docs/releases/100-199/RELEASE_0.2.144_TESTS.md).

## v0.2.143 — Map styles, topography and real GPS altitude

- **Map → Layers → Base map** now offers **Default**, **Satellite**, and **Topographic**. Default retains the existing OpenRF dark/light vectors and optional installed regional offline tiles. Satellite loads USGS Imagery Only aerial tiles; Topographic loads USGS Topo tiles with contour lines and shaded relief. Both USGS styles are optional **online-only** and intended primarily for U.S. coverage; they do not install or cache imagery offline.
- A small **ALTITUDE** indicator sits between the map clock and the Emergency shortcut. It displays feet from a *fresh, actually reported* browser GPS altitude or opt-in local gpsd 3D fix, including the supplied vertical uncertainty when available. Missing or stale altitude shows **— ft**, never a fabricated value. Mean-sea-level and ellipsoidal height are explicitly distinguished when the receiver tells us which it is; this is not a surveyed ground elevation.
- Satellite/topographic selections send the **viewed map tile area** to the USGS service, not raw RF findings or GPS logs. Default is always selected on a new app load, preserving the offline-first startup. See [v0.2.143 verification](docs/releases/100-199/RELEASE_0.2.143_TESTS.md).

## v0.2.142 — Emergency tabs stay in place

- **Emergency tab buttons now switch content without automatically scrolling the page to the tab bar.** This applies to Dashboard, SOS & Check-ins, Radio & Messages, Plans & References, and Backup & Data, including keyboard and programmatic tab changes.
- Dashboard **Quick access** buttons still intentionally reveal their chosen field; the five navigation tabs do not. All existing emergency forms, the persistent immediate-danger warning, and private stored records are unchanged.
- See [v0.2.142 verification](docs/releases/100-199/RELEASE_0.2.142_TESTS.md) for tests and installation.

## v0.2.141 — Emergency tabs repair

- **Fixes the v0.2.140 Emergency regression:** The new tab buttons could highlight but not actually switch sections because `emergency-tabs.js` was missing from the loopback server's permitted static files. The new breadcrumb GPS-follow math script was blocked for the same reason; both are now served, with HTTP tests.
- The Emergency Dashboard opens with the **operations snapshot first** and **device survival/departure checks second**. Quick shortcuts appear below those; the other workspaces have dedicated tabs. Five individual buttons replace the boxed button tray, with the last tab renamed **Backup & Data**.
- The original emergency form IDs/data and send-confirmation gates are unchanged. See [v0.2.141 verification](docs/releases/100-199/RELEASE_0.2.141_TESTS.md); install this complete ZIP using the normal updater.

## v0.2.140 — Emergency dashboard tabs and live track backtrack

- **Emergency** now opens on a compact Dashboard tab, with SOS & Check-ins, Radio & Messages, Plans & References, and Device & Backup always one tap away. The official emergency-channel notice remains visible and no navigation or tab change sends any messages. Existing forms and data are preserved.
- Under **Map → GPS tracks → Saved tracks**, a stopped walking or driving track offers **Follow reverse track (GPS)**. After explicit consent and a fresh accurate browser GPS fix, the map displays your reported blue position against the reverse historical line, approximate distance along that line to its original start and off-track/accuracy warnings. **Stop** and tab hiding end the unsaved position watch.
- **Route to recorded start** still asks local Valhalla for a new appropriate route; **Reverse track preview** still shows stored history without a GPS watch. The live reverse mode is *not* trusted turn-by-turn routing and does not verify road or path access. Do not operate the screen while driving.
- See [v0.2.140 test and install notes](docs/releases/100-199/RELEASE_0.2.140_TESTS.md). Device GNSS, offline graph coverage, browser behavior, daylight map visibility and the 1280×800 seven-inch touchscreen require real-world testing.

## v0.2.139 — Private walk/drive tracks and map controls

- The map's right-hand four-button rail and lower-right settings gear remain visible during GPS walking and driving follow, including at the planned **1280×800 seven-inch** landscape size. Compass/recenter/tool spacing is more consistent. Emergency's sidebar icon matches other sidebar icons; Analysis cards stack full-width.
- Under **Map → right-side GPS pin → Walking & driving tracks / backtrack**, choose a travel mode, name the trip, and manually **Start recording**. Stop to save; tab hiding stops the browser-only GPS watch. If following a Valhalla route, a separate optional **Record this walk/drive** button appears on the guidance panel.
- For a saved track, **Reverse track preview** draws the recorded points in reverse. **Route to recorded start** requests a fresh browser location and a *new* local Valhalla route for the saved travel mode. It may use different roads or paths, and requires explicit Start navigation afterward; no historic line is assumed drivable or walkable. GPS data remain local unless intentionally exported.
- See [v0.2.139 verification and installation notes](docs/releases/100-199/RELEASE_0.2.139_TESTS.md). Background/locked-screen recording, precise hardware-GNSS logging, exact reverse-track turn guidance and live outdoor route safety remain unsupported.

## v0.2.138 — Walking recovery and UI refinements

- The Destination selected map popup places **Walking directions** above a side-by-side **Change start / Change destination** row. Radio Receiver cards have separation, the Spectrum sidebar label is now **Signal Viewer**, and Emergency uses the header warning triangle.
- While live pedestrian GPS follow is off a mapped path, a **Replan walk from here** control can ask local Valhalla for a new route. It never reroutes in the background or records positions; a successful replacement pauses follow for review. See [v0.2.138 verification notes](docs/releases/100-199/RELEASE_0.2.138_TESTS.md).

## v0.2.137 — Start walking navigation

- Valid local Valhalla walking routes now have an opt-in **Start walking navigation** control. Fresh, accurate real GPS positions drive map-follow and approximate current/next mapped maneuvers; the **Stop** button ends the session. Weak, stale or off-route fixes pause turn advancement.
- This is a GPS-follow aid, not verified trail safety: no automatic walking rerouting, speaking, path access verification or GPS history recording. See [v0.2.137 test and install notes](docs/releases/100-199/RELEASE_0.2.137_TESTS.md).

## v0.2.114 — Roomier route chooser without scrollbar overlap

- The map's **Choose a route** popup expands farther toward the bottom of the map, stopping above the lower-left map attribution/info icon and bottom controls. In the normal two-route view, both cards, their differences and the Start navigation button should fit without requiring scrolling on an 800×480 landscape display.
- Route cards have a small reserved gap from Firefox's transient scrollbar, even when it disappears during a screenshot. Extremely long route text can still scroll, with Start navigation always accessible below it.
- Closing **Choose a route** with × still clears the current trip, but now automatically opens **Where to?** so you can enter the next destination. The expanded search uses a compact × button instead of the words Close search.
- Choosing **Route preferences** from an open Where to? form now places the gear panel over it without collapsing or clearing the form. Closing the gear reveals the same destination and starting-point entries.
- The v0.2.113 Start navigation button, ×-to-discard operation and aligned bottom-right popups are retained; the camera and road calculations are unchanged.

See [v0.2.114 test notes](docs/releases/100-199/RELEASE_0.2.114_TESTS.md).

## v0.2.113 — Start navigation directly after selecting a route

- The **Choose a route** panel now has an obvious, full-width **Start navigation** button. Tap **Main route** or **Alternate route** to select the teal preview, then tap the button to begin the existing opt-in GPS follow mode on that choice.
- The **×** on Choose a route now **discards the entire current trip** (road lines, directions, temporary origin/destination pins and unsaved address fields). A discarded trip is not silently restarted; saved destinations and avoidance preferences stay untouched.
- The Start navigation button remains visible at the bottom of the route chooser while route summaries scroll above it on a small landscape touchscreen. The same safety checks still require a real Valhalla driving route; it cannot begin navigation on a straight-line preview.
- There is no change to route calculations, mapped camera counts, avoidance priorities, provider configuration, or location storage. GPS access is requested only when navigation is started.

See [v0.2.113 test notes](docs/releases/100-199/RELEASE_0.2.113_TESTS.md). The prior v0.2.112 camera-count repair and Maximum avoidance option remain in place.

## v0.2.112 — Restore reliable camera counts + optional maximum avoidance

- **Regression fixed:** A reported camera within 120 m of the road is counted even if its mapped lens heading appears to face away. v0.2.111 mistakenly subtracted these points, which could report zero and prevent Valhalla from generating an alternate. Camera direction is now supplemental *uncertain* context only, not a reason to hide a report or withhold route comparison.
- **Route preferences → Camera routing priority** now provides **Balanced** (previous one-alternate behavior, default) and **Maximum avoidance**. Maximum mode makes up to four bounded local Valhalla requests, each avoiding selected nearby mapped camera points, then prioritizes the candidate with the fewest nearby reports regardless of distance or estimated time. Extra checks are bounded to protect local resources and can fail when routes or data are unavailable.
- **Route choice stays yours.** Maximum mode recommends an alternate if it actually reduces nearby reports, including when the detour is considerably longer. It doesn't silently start guidance or promise a camera-free trip. An unchanged/impossible/partially mapped route stays clearly qualified. Category selection and the new priority are stored only in the existing browser-local preference.
- No change to offline map rendering, database schema, GPS logging, hardware scans, credentials, sensor plugins or Valhalla's local-only network endpoint.

See [v0.2.112 test notes](docs/releases/100-199/RELEASE_0.2.112_TESTS.md). The previous release's directional `0 possible encounters` may have been a false negative; **use this release's conservative nearby camera count** for comparing routes.

## v0.2.111 — Direction-aware camera route comparisons

- **Choose a route** now distinguishes a camera *point near the road* from a **potential directional encounter**. When a camera has a usable mapped lens bearing (degrees, compass point or clockwise range), OpenRF checks whether the drawn road includes an oncoming travel segment in front of it. A nearby point facing away from that route no longer automatically increases the possible-encounter number. An alternate can now show **0 possible encounters (1 nearby)** if the mapped direction supports that estimate.
- The alternate card compares potential encounters alongside distance and minutes, explains reports excluded from the directional estimate, and states when camera directions are unknown. Clicking a camera map pin shows its recorded lens heading or **unknown**, so you can see whether the input evidence exists. Missing/malformed direction information **never** turns a nearby report into an asserted zero.
- This is a cautious geographic estimate—not verified camera coverage, enforcement direction, detection capability, or operational status. A camera may view multiple directions or lanes; OSM direction tags and road geometry can be wrong. Source catalog imports, local user databases, the Valhalla road graph, offline map rendering, and automatic uploads are unchanged.

See [v0.2.111 verification](docs/releases/100-199/RELEASE_0.2.111_TESTS.md). An example screenshot is not enough to confirm whether the particular Pine Grove-area camera has a mapped heading; check its map popup after installing. If the heading is unknown, OpenRF conservatively keeps that nearby report in both routes.

## v0.2.110 — Distinct road alternatives and readable route tradeoffs

- The local camera-aware Valhalla comparison now checks the **actual road geometries**, rather than assuming any second response is an alternate. Same-road, slightly altered or differently sampled shapes are suppressed; equal mileage/time/report counts do **not** hide genuinely different road paths. When only one distinct road exists, the main route remains selected without a redundant chooser.
- On the map, **Choose a route** cards now stack vertically for the 5-inch landscape layout. Each keeps total miles, estimated minutes and nearby mapped camera report count. A genuine alternate also explains the difference relative to Main, such as **2.0 mi longer · 5 min slower · 4 fewer mapped camera reports**. Unknown/partial counts remain explicitly qualified.
- The dashed amber map line is reserved for a genuinely distinct second route, rather than overlapping the selected teal road. No changes to route-provider selection, privacy controls, road graph files, offline map renderer or browser GPS are included.

See [v0.2.110 verification](docs/releases/100-199/RELEASE_0.2.110_TESTS.md). Route availability still depends on local Valhalla and the installed regional road graph; camera positions are reports, not verified real-time operation or route safety.

## v0.2.109 — Choose a starting point in Where to?

- The **main map's Where to? → Get directions** panel now shows **From: Current location → Change**. A compact editor accepts typed addresses, saved places or coordinates, can select **Pick start on map**, and provides **Use current location** to restore the default. The optional Plan a trip form uses the same underlying origin; edits in either place are reflected in both.
- After using **Choose destination on map**, the destination popup now offers **Change start** without requiring the user to open Plan a trip. A map-picked custom origin returns to the quick search with the destination preserved. Changing the start invalidates old directions; it never creates a false road route or a GPS history entry.
- The main search also includes **Check local road router**. It makes an explicit loopback readiness request and gives a concrete Docker start hint when the existing Valhalla service is unreachable. It does not start Docker, download maps or restart other services. A route still needs the running local road graph; offline visual map files are not sufficient.
- Preserves the separate right-side Map settings, bottom-right readiness gear, working online vector selection and all v0.2.108 navigation features. The regional offline vector rendering failure is **still unresolved**.

See [v0.2.109 verification](docs/releases/100-199/RELEASE_0.2.109_TESTS.md). No sensor drivers, private databases, map archives or local Valhalla containers were modified.

## v0.2.108 — Unify readiness under the gear + choose your own starting point

- The **Map settings** icon (folded map on the right side) stays where it was, including the online/offline vector source switch and OpenRF Light/Dark controls. The separate **Offline navigation readiness** card has moved from below the map into the **bottom-right navigation gear**, alongside route, camera-alert and optional MapTiler address-provider settings. Its check remains strictly user-triggered and read-only. The gear sheet scrolls above its button on an 800×480 landscape display.
- Under **Plan a trip → Starting point**, the default remains a recent permissioned browser position, but you can now **type a custom starting address**, enter coordinates, choose a saved place, or select **Pick starting point on map**. A map tap places an explicit teal origin marker without replacing the red destination or recording a survey/GPS history point. You can use the existing **Use fresh browser location** control to return to the default.
- Both the optional full trip form and the main **Get directions** action now resolve a typed starting address when you have explicitly selected a custom origin. An origin change invalidates previous road directions and alternatives, leaving the destination choice intact. Map-tap picking restores pan after one tap or Escape, and map control taps and drags remain excluded.
- The prior regional **offline vector basemap rendering issue remains under investigation**. The operator confirmed that switching to **Use online vectors** restores geography in the same Firefox session; this release leaves that preference and the working map renderer alone. Local map/status reports show files exist, but not that Firefox decoded all regional tiles. Do not infer a Valhalla road route from vector tile readiness.

See [v0.2.108 verification](docs/releases/100-199/RELEASE_0.2.108_TESTS.md). No sensor drivers, private databases, installed tiles, wireless services or network binding behavior were changed.

## v0.2.107 — OpenRF identity across the actual software

- The Linux web console now uses the **official OpenRF brand-kit wordmark** in its sidebar, replacing the placeholder circle; the 32px browser favicon, mobile touch icon and app manifest all use the original supplied icon artwork. Only the runtime assets are packaged, not another copy of the full brand kit.
- The local Python server explicitly serves the six approved PNG images, including `/favicon.ico` as PNG content, instead of returning an HTTP 404. The main stylesheet and camera-overlay script have release-specific URLs to avoid a stale cached layout.
- Skip invalid world-wrapped camera-layer bounds at the zoomed-out map overview (e.g. west longitude less than -180), preventing the 400 errors shown in Firefox's Network panel. The overlay resumes loading when the visible area has valid geographic bounds. No surveillance camera locations are fabricated.
- **Still under investigation:** a successful 200 response for `/api/vector/styles/dark.json?offline=1` confirms the style document is available, **not** that local vector tiles and glyph ranges rendered. This update does not claim to repair the user's blank regional basemap. Use `/api/vector/status` and Firefox's Network and Console tabs to inspect those tile/glyph requests; see [release checks](docs/releases/100-199/RELEASE_0.2.107_TESTS.md).

The app stays bound to localhost and is not automatically exposed to Wi-Fi, HaLow or the internet. No local GPS, SQLite, radio or private investigation files were changed.

## v0.2.106 — Keep vector maps alive during GPS zoom

- A single failed/aborted MapLibre tile request during the automatic nationwide-to-regional source switch no longer triggers a coordinate-grid fallback. The source error is logged and shown as a small notice while the vector renderer stays available for remaining local tiles.
- A 12-second style timeout now leaves the vector map running with a diagnostic; it cannot destroy a potentially recoverable offline map. Truly unavailable MapLibre/WebGL still has the explicit coordinate fallback. This targets the reported issue in which nationwide geography briefly appears, then disappears during GPS fly-to.
- The v0.2.105 landscape settings popup and message badge are unchanged. See [v0.2.106 verification steps](docs/releases/100-199/RELEASE_0.2.106_TESTS.md).

## v0.2.105 — Visible base-map recovery + landscape settings sheet

- Distinguish **vector style loaded** from **geographic map features actually rendered**. On a silent/empty map, show a small non-blocking explanation, then attempt installed Amador/Calaveras vector tiles when the online map is unavailable and Auto mode allows it. A regional fallback explicitly frames its limited coverage instead of remaining at an empty nationwide zoom. Explicit Online preference is honored.
- Anchor the map's bottom-right gear popup above the button, within the screen, and scroll long preferences inside the popup at 800×480 landscape.
- No modifications to stored GPS data, map tile archive, network interface, database schema or dependencies. Hardware/driver/browser-specific rendering remains unverified; see [v0.2.105 test instructions](docs/releases/100-199/RELEASE_0.2.105_TESTS.md).

## v0.2.104 — Regional vector recovery and compact message counter

The app checks its **bundled Amador/Calaveras vector map and fonts before the map starts**. Its original full-USA overview retains the online OpenRF style, while a real, permissioned browser location inside the custom offline region automatically selects the installed local vector tiles. A subsequent fix outside that region can restore global online coverage. Operators can explicitly choose **Use offline regional vectors** or **Use online vectors** under Map settings; this non-location preference survives refresh and overrides automatic selection.

If the online vector style fails before loading, OpenRF now makes one bounded attempt with the bundled offline vector source before giving up on vector rendering. A synchronous MapLibre/WebGL startup exception is reported with the actual short browser error. The coordinate fallback clearly distinguishes a *valid installed vector archive* from a missing raster package, and explains that WebGL is required to draw vector tiles. Browser GPU/WebGL failures cannot be fixed merely by switching tile sources. The maps, live GPS, navigation, observations and local data remain intact.

The map-header unread badge now overlaps the upper-right corner of its **envelope glyph**, not the larger tap target, and the envelope returns to a 20px glyph within a compact 42px control. Existing genuine incoming-unread counts, independent inbox links and navigation behavior are preserved. No new map download, location upload, telemetry, Python dependency or database migration. See [v0.2.104 troubleshooting and verification](docs/releases/100-199/RELEASE_0.2.104_TESTS.md).

## v0.2.103 — Two OpenRF nodes can be configured for Reticulum TCP

Under **Reticulum → TCP connections**, OpenRF can now request a local TCP listener on a chosen port (default 4242) and/or a direct outbound `TCPClientInterface` to a separately confirmed **numeric private IPv4** peer. The outbound peer setting accepts loopback and RFC1918 private addresses only; DNS hostnames and public IP addresses are intentionally excluded. Neither connection is attempted until **Enable LAN messaging** is explicitly pressed. The Reticulum/LXMF packages remain optional, and the service's own unauthenticated HTTP API stays bound to localhost. An OpenRF TCP connection is not a remote web-dashboard login, internet service, or proof of successful LXMF delivery.

You can rehearse the two-device workflow on a single Linux/WSL computer *without radio hardware*: start `bash /mnt/c/projects/OpenRF/scripts/run-two-node-lab.sh`. Two independent local consoles open at `http://localhost:8871` (Box A) and `http://localhost:8872` (Box B), using separate temporary SQLite databases and Reticulum identities. In A, check **Accept direct Reticulum TCP connections** (port 4242), confirm and Enable. In B, check **Connect to another OpenRF / Reticulum TCP listener**, set 127.0.0.1 and 4242, confirm and Enable. Share the two LXMF addresses and use manual announcements and inbox checks. Live messaging requires `rns` and `lxmf` installed in the **Python interpreter running both consoles**; this release's automated tests only use fakes because these optional packages were unavailable. Closing the lab stops both local consoles but preserves their private lab files for the operator to review or remove.

The **Field network ordinary-Wi-Fi hotspot** now requests IPv6 link-local support (alongside its existing shared IPv4/DHCP) so that Reticulum's AutoInterface may use IPv6 multicast peer discovery. Whether the selected AP hardware and actual phone/box clients can exchange Reticulum packets remains unverified; existing v0.2.102 WPA2 and explicit start/stop safeguards remain. The hotspot is still **not HaLow**. A real long-range HaLow bridge will need an appropriate supported device, vendor drivers, a working IP link and separate hardware tests.

**Status accuracy:** OpenRF currently records the fact that a TCP client/server was requested and any real RNS interface counters available; it does **not** claim another box was reached or that an encrypted LXMF message was delivered merely because a socket was configured. An LXMF outbound status of `QUEUED_WITH_LXMF_NOT_DELIVERED` or `PATH_REQUESTED_NOT_SENT` remains what it says. We will add end-to-end delivery-receipt testing once the optional runtime packages can be exercised. See [v0.2.103 test and lab guide](docs/releases/100-199/RELEASE_0.2.103_TESTS.md).

## v0.2.102 — Create a local Wi-Fi hotspot (explicitly)

In **Hardware → Field network → Local Wi-Fi hotspot**, choose an ordinary Linux Wi-Fi adapter, enter a 1–32 character network name, then generate or enter a 12–63 character WPA password. Press **Start hotspot** and read the confirmation. If supported by Raspberry Pi OS / Linux NetworkManager, the box creates a WPA2-protected ordinary Wi-Fi access point with local DHCP; phones and laptops can join that Wi-Fi network. Press **Stop hotspot** to disconnect clients and delete the OpenRF-owned NetworkManager profile. Opening Hardware never creates or joins any network.

**Safety and scope:** OpenRF refuses to use an already connected adapter, requires an OS AP-mode report, and disables automatic hotspot startup. NetworkManager's `ipv4.method shared` may share another active internet uplink; this is disclosed before enabling the AP. The **OpenRF dashboard and unauthenticated JSON API remain localhost-only**—joining the hotspot does *not* give a phone access to that UI. The hotspot is **not** Wi-Fi HaLow, a long-range mesh or a Reticulum gateway; the separate HaLow and Reticulum work remains opt-in. Real AP capability and NetworkManager permissions must be checked on the target Pi; WSL usually cannot see a Windows internal Wi-Fi radio directly.

The hotspot password is only sent on an explicit local Start request. OpenRF does not save it in the database, state JSON, diagnostics or browser storage, but NetworkManager does retain credentials in its own profile until the profile is deleted. Like other NetworkManager CLI tools, this first iteration also passes the WPA password in a short-lived local process argument; avoid using it on shared untrusted Linux accounts. An orderly OpenRF shutdown tries to stop its own hotspot. An abrupt power loss may leave the owned profile behind until OpenRF is restarted and **Stop hotspot** is used. No arbitrary connection profiles are touched.

The Mesh connections, Field network and HaLow Hardware cards now have consistent vertical separation, including in the ~800×480 touchscreen layout. See [v0.2.102 verification guide](docs/releases/100-199/RELEASE_0.2.102_TESTS.md).

## v0.2.101 — Long-range field-network foundation + offline trip preflight

Under **Hardware → Field network · gateway foundation**, OpenRF now inventories Linux-visible regular Wi-Fi and recognized HaLow candidate interfaces separately, along with PHY-supported access-point/station mode hints where the optional Linux `iw` utility can report them. Explore five planned roles: **local phone/laptop hotspot, long-range HaLow access point, HaLow station, two-radio field gateway and Reticulum transport**. An explicit **Inspect Linux network capability** button collects only host interface and driver-mode hints; it never creates a hotspot, scans, connects, sends traffic, changes routes/firewalls or enables a Reticulum transport. A network interface reporting AP support is not proof of usable HaLow or simultaneous AP/station operation. Ordinary phones still need conventional Wi-Fi for their local connection.

Under **Map → Offline navigation readiness** (collapsed until opened), a new explicit **Check offline readiness** button reports three separate prerequisites: whether local Valhalla responds on loopback, whether bundled regional vector map/font data are usable, and how many user-installed raster map packages are available. **Visual map tiles do not contain a drivable road graph.** A running Valhalla service does not guarantee coverage for a chosen journey; only a real route calculation does. The preflight does not request, save, or guess GPS locations, start navigation, fetch internet data or imply live traffic. Existing navigation routes, map controls, messaging and manual HaLow settings remain unchanged.

Both additions are the next **software foundation**, not yet an active Wi-Fi hotspot, HaLow mesh, Ethernet bridge, shared mobile access point or tested hardware gateway. Actual activation needs compatible Pi OS drivers, adapter AP-mode testing, WPA security, DHCP/routing design, verified RF links, regional settings and a separately authenticated LAN management surface. OpenRF's unauthenticated local HTTP service remains loopback-bound. See [v0.2.101 test guide](docs/releases/100-199/RELEASE_0.2.101_TESTS.md).

## v0.2.100 — Wi-Fi HaLow Linux connection diagnostics

The **Hardware → Wi-Fi HaLow** panel now includes an explicit **Inspect local link** control for Linux-visible interfaces with recognized HaLow driver hints. The one-shot diagnostic reads the interface's kernel operational/carrier state, IPv6 link-local prerequisite, local cumulative RX/TX bytes, packets, errors and drops, and, if installed, the read-only Linux `iw dev <interface> link` association report. Inspecting never scans, associates, sends test packets or changes the radio, IP routing or Reticulum. It never displays Wi-Fi network names, BSSIDs, MAC addresses or IP addresses. All network-interface counter values are transferred as exact decimal strings; the browser compares monotonic samples only for the same candidate/driver, with an explicit reset warning instead of negative deltas.

A driver hint or Linux association **does not prove HaLow RF peer reachability, an actual IP/multicast path, RNS AutoInterface transport or delivered LXMF messages**. `iw` may not support every HaLow vendor driver; unavailable/unsupported states remain clear. Without HaLow hardware this diagnostic correctly reports no candidate to inspect. The separate v0.2.99 Reticulum opt-in selector is unchanged and remains default-off. No background probe, new dependency, persistent scan log, location collection or database migration was added. See [v0.2.100 diagnostics and test guide](docs/releases/100-199/RELEASE_0.2.100_TESTS.md).

## v0.2.99 — Optional HaLow-only Reticulum AutoInterface selection

The existing **Hardware → Wi-Fi HaLow** panel now also identifies whether a driver-associated Linux interface is **eligible for explicit Reticulum selection**: it must be OS `UP`, not report carrier explicitly absent, and have an IPv6 link-local address. These are **only local prerequisites**; neither device identification nor link-local IPv6 proves HaLow association, peer reachability, IPv6 multicast or actual Reticulum/LXMF delivery. No IP address, MAC, SSID or USB serial number is returned. Ordinary Wi-Fi interfaces do not qualify just because they are up.

In **Messages → Reticulum → Wi-Fi HaLow IP link**, first choose **Check HaLow interface (read-only)**. If the vendor-configured Linux device meets the prerequisites, you can check **Use one selected HaLow interface**, select it and then intentionally **Enable LAN messaging**. A separate confirmation warns that Reticulum may emit IPv6 multicast/UDP traffic on that interface; **Stop Reticulum** ends the worker. OpenRF validates the candidate again immediately before starting Reticulum. If the driver, UP state or IPv6 link-local prerequisites are missing, the server rejects the operation without creating a worker.

Selecting HaLow adds Reticulum's documented `devices = <interface>` restriction to a **temporary managed AutoInterface configuration**, preserving your original private RNS settings. With the option off, legacy LAN/TCP and one- or two-RNode behavior is unchanged. If the optional TCP listener is enabled separately, it still listens across adapters; Reticulum transport forwarding remains a different consent-gated RNode option. The HaLow selector does not connect or configure an AP/station, install drivers or firmware, adjust firewall/region/IP, scan RF, make a BATMAN-adv mesh or verify the link. To work in the field, first configure compatible 802.11ah hardware in Raspberry Pi OS with the correct vendor package and verify it independently. See [v0.2.99 test notes](docs/releases/000-099/RELEASE_0.2.99_TESTS.md).

## v0.2.98 — Passive Wi-Fi HaLow (802.11ah) readiness

Open **Hardware → Wi-Fi HaLow · 802.11ah**. The new compact panel checks Linux-visible Morse Micro (`morse`) and Newracom (`nrc`) kernel-driver hints, matching USB vendor descriptions, network-interface names, the OS-reported carrier/operational state and available optional vendor commands. **Refresh HaLow readiness** repeats a read-only local check; no association, Wi-Fi scan, driver installation, firmware download, configuration, IP bridge, route, mesh relay or RF transmission is initiated. The local `GET /api/wifi-halow/status` endpoint reports candidates conservatively, never calling them operational.

USB descriptions and driver names are **only possible hardware indicators**; even an interface marked `UP` with carrier cannot establish HaLow association, IP traffic, Reticulum connectivity or radio range. A generic `wlan0`, an Ethernet connection and an arbitrary 900 MHz adapter are not considered HaLow evidence. The API does not expose SSIDs, MAC addresses, USB serial numbers, GPS coordinates, messages or contacts. WSL without passed-through hardware reports its limitation plainly. On-device Linux/Pi tests are still needed before any live functionality can be claimed.

The optional checklist points to official [Morse Micro Linux drivers](https://github.com/MorseMicro/morse_driver) and [Newracom NRC7394 host software](https://github.com/newracom/nrc7394_sw_pkg). The selected hardware, Raspberry Pi kernel, firmware and board calibration files must match; any HaLow station/AP or permitted-region configuration is a future user-controlled step outside OpenRF. Reticulum AutoInterface can only use HaLow once the OS independently has a working IP network. No mandatory dependencies, database changes, hosted service or new transmitting features. See [v0.2.98 test notes](docs/releases/000-099/RELEASE_0.2.98_TESTS.md).

## v0.2.97 — Unified, read-only mesh connection manager

On **Hardware → Mesh radio connections**, view the actual local OpenRF USB-session and Reticulum worker states in one compact panel, along with Linux-visible USB serial endpoints, which service has requested a port, and RNS-reported interface counts. Each report is a one-shot, read-only status check: opening Hardware and choosing **Refresh connections** never probes a radio, starts a mesh service, connects to a device or transmits.

The panel keeps evidence distinct: **Meshtastic USB session open** means a compatible SDK connection was opened, not that another radio is in RF range. **Reticulum RNode requested** means the user started a worker with that USB interface, not that firmware, frequency compatibility, an active over-the-air link or message delivery has been verified. **Not claimed by OpenRF** does not guarantee a port is available to other processes. Linux permissions and missing-device states are called out explicitly; Wi-Fi HaLow remains unverified. Only local status is displayed—no contact names, LXMF addresses, message text, GPS positions or USB serial numbers.

Use **Open Mesh messaging** or **Open Reticulum** to make connections on their existing opt-in pages. The new **Disconnect Meshtastic** and **Stop Reticulum** buttons require an additional confirmation; they use the established local API stop operations and leave saved contacts and opt-in history intact. The two messaging pages refresh their status after a stop from Hardware. Nothing here changes Meshtastic firmware roles or automatically enables a Reticulum relay. There are no new required Python packages, database migrations or online services. See [v0.2.97 test notes](docs/releases/000-099/RELEASE_0.2.97_TESTS.md).

## v0.2.96 — Two separate RNode radios and real interface-counter comparisons

The Reticulum hardware setup now allows **one or two separate USB RNode devices**. The second radio is optional and off by default. Each RNode has a different Linux USB serial port and its own operator-selected frequency, bandwidth, TX power, spreading factor and coding rate. The old single-radio setup and API remain compatible. Selecting both builds two independent `RNodeInterface` entries in OpenRF's isolated runtime configuration; it does **not** convert a single dual-transceiver board to `RNodeMultiInterface`. All radio access still requires explicit **Enable LAN messaging** and confirmation that the radios may transmit. The relay/transport option remains independently opt-in. Both ports must be distinct, and neither may be in active use by the Meshtastic bridge.

The Reticulum **Connection diagnostics** section now compares interface RX/TX byte counters across deliberate refreshes. For each reported interface, it displays exact increases since the previous check when RNS provides two valid, monotonic counter readings. If the Reticulum worker stops, a counter resets, or no reading exists, it reports that no comparison is available. **These byte changes are not RF signal strength, link quality, remote reception, measured data rate, route success, or LXMF delivery receipts.** Peer counts remain local Reticulum-reported entries and are not verified nearby-radio scans.

This is infrastructure groundwork for the portable Pi with modular LoRa. It does not require new packages or add automatic transmissions, uploads, new SQLite migrations, Wi-Fi HaLow drivers or BATMAN-adv setup. See [v0.2.96 tests and setup](docs/releases/000-099/RELEASE_0.2.96_TESTS.md). Real RNode hardware and a two-device live relay still require validation.

## v0.2.95 — Optional RNode/LoRa and Reticulum relay groundwork

Open **Messages → Reticulum → RNode / LoRa hardware & relay setup**. Select **Check USB ports (read-only)** to see Linux-visible USB serial candidates and their process permissions. A visible port **does not** establish that an RNode, SX1262, antenna or working LoRa link is present. Under WSL, USB passthrough to Linux is generally necessary.

With a compatible RNode running actual RNode firmware, you can explicitly check **Add selected USB RNode when I enable Reticulum**, select a `/dev/ttyUSB*` or `/dev/ttyACM*` candidate, and configure a conservative, operator-reviewed 902–928 MHz profile: frequency, bandwidth, TX power, spreading factor and coding rate. The example values 915 MHz / 125 kHz / 7 dBm / SF8 / CR5 are **inputs, not a verified legal, supported, or interoperable operating profile**. Confirm your specific radio's supported frequency, antenna, regional transmit rules, channel agreements and duty-cycle limitations first. Press **Enable LAN messaging** and confirm the RF-start warning to start the separate Reticulum worker with this additional interface. Its startup may configure the radio and **transmit an LXMF announcement**. RNode is OFF by default. **Stop Reticulum** terminates the worker. The original AutoInterface and optional TCP listener remain available without RNode.

An independent, default-OFF **Enable Reticulum transport forwarding / relay** option is available only with the selected USB RNode. It requires a second explicit confirmation and tells Reticulum to forward eligible network traffic between interfaces. This is not a guaranteed repeater/link, and is best suited to a deliberate long-running stationary node; it can increase RF airtime and battery use. Its setting only applies to the temporary generated config, never rewriting the private operator-managed Reticulum config or saved identity. One serial radio cannot simultaneously be controlled by Meshtastic and RNode software; these remain **separate, non-bridged protocols**. The OpenRF API also rejects attempts to use the same selected USB port for both while one connection is active.

Wi-Fi HaLow (802.11ah) remains **not verified / future hardware work**: OpenRF does not install drivers, establish a HaLow network, configure BATMAN-adv or claim that a Linux Wi-Fi endpoint is HaLow-capable. Reticulum's existing AutoInterface can use an independently configured compatible network interface when it actually functions. This patch introduces no new required dependencies, SQLite migrations, background discovery, automatic radio connections or uploads. Live RNode/Sideband/mesh forwarding and Raspberry Pi hardware behavior remain to be tested. See [v0.2.95 test and setup guide](docs/releases/000-099/RELEASE_0.2.95_TESTS.md).

## v0.2.94 — Dedicated Reticulum conversation threads

The Reticulum inbox now starts with a **conversation list**, including contacts and other LXMF peers with available messages. Select a person to open a separate, full-width thread with the newest messages at the top and one message composer beneath. The thread header shows the contact name and full 32-character address, with a single **Copy address** control and **Save contact** option when needed. The repeated Reply and Copy buttons have been removed from individual bubbles in this view.

Use **← Conversations** to return to the list, or **+ New message** to enter an address manually. Tapping **Message** on a saved contact opens their thread directly. Unsent drafts are kept separately for each conversation in the browser's current memory (not saved to disk); switching recipients does not mix them. Outgoing LXMF texts still say queued, not delivered. The working unread counters and **Mark all as read** action remain unchanged; merely viewing a thread does not clear them. This is an in-page conversation view, not a new browser URL. See `docs/releases/000-099/RELEASE_0.2.94_TESTS.md`.

## v0.2.93 — Persistent unread indicators while reading

The Mesh and Reticulum inboxes now count new received messages **even when you are already on the corresponding messaging page**. Opening, refreshing, or remaining on an inbox never silently dismisses its unread badge. Each inbox has a compact **Mark all as read** button; only selecting it (or explicitly deleting all messages) clears that inbox's count. The header envelope remains the combined unread total, with independent counts in its Mesh and Reticulum choices and in the sidebar. On the map-first page, the compact envelope appears only while there are unread messages.

Both inboxes also use readable **text-message bubbles**: received texts on the left and outgoing/submitted texts on the right, with compact local timestamps and clear routing/delivery-status caveats. Mesh conversations now display **newest first** too, matching Reticulum. This remains an offline-first local messaging UI; there are no invented delivery/read receipts, network connections, or fake messages.

Unread counts are based on genuine inbound event sequences, not sent texts, history replay or delivery receipts. They persist through refresh of the same browser tab where session storage is available. A brand-new tab still establishes its own baseline; messages that arrived before it opened are not automatically identified as unread. No backend, network, or message-storage changes were needed. See `docs/releases/000-099/RELEASE_0.2.93_TESTS.md`.

## v0.2.92 — Newest messages first

Reticulum inbox messages now display **newest first**, both in All messages and in a selected contact conversation. The ordering is based on the worker's or local history database's original event order, including when several messages share the same second. Automatic refreshes leave the user at the latest message when already at the top and preserve the viewing position when reading older messages.

Saving a contact with an LXMF address already on the contact list now produces a clear **already saved** warning, without overwriting its nickname. Choose **Edit → Update contact** to intentionally rename a saved address, or **Cancel edit** to return to adding. The local API also rejects duplicate creates, while SQLite's address-unique key prevents duplicate records. Reply, Copy address and optional private history are unchanged. See `docs/releases/000-099/RELEASE_0.2.92_TESTS.md`.

## v0.2.91 — Private Reticulum contacts and optional conversation history

The Reticulum screen now supports saved contacts (verified-by-you nicknames for public 32-character LXMF addresses), per-peer conversation filtering, and opt-in local SQLite history. Saved history holds at most 1,000 messages, remains available after the Reticulum process stops, and lives exclusively under the private runtime data directory. History is off by default; enabling includes the current in-memory session and future messages, and turning it off removes saved texts while preserving your contacts. You can clear saved and current-session messages explicitly. **Message bodies are not encrypted at rest.**

Received messages retain the server-observed LXMF signature-validation status; outgoing messages are labeled *queued with LXMF, delivery not confirmed*. A path request is still explicitly **not sent**. Connection details display RNS-reported interface/peer/client counts without treating them as receipt verification. This release does not enable a Reticulum transport or TCP listener automatically. See `docs/releases/000-099/RELEASE_0.2.91_TESTS.md`.

## v0.2.90 — Message picker, dependable unread alerts, and page navigation

The header envelope on non-map pages now opens an accessible **Mesh messages / Reticulum** chooser, with separate unread totals alongside each option. Unread counts remain per inbox and are retained during refresh in this tab (using session storage when available); newly received messages are counted from the backend's inbound event sequence, not outgoing sends or historical rows. A temporary Reticulum disconnect no longer silently clears an unread badge. The Meshtastic inbox also checks its read-only local history while disconnected, catching any final messages received just before the USB link dropped. These checks never reconnect, transmit, or announce automatically.

OpenRF now opens **Map** by default in a new tab at all screen sizes, puts Map above Overview in the sidebar, and restores the selected page when the same tab is refreshed. Page selection is tab-scoped, not a permanent preference. The header envelope stays hidden over the fullscreen map to keep the 5-inch layout uncluttered; Messages remains available from the sidebar. See `docs/releases/000-099/RELEASE_0.2.90_TESTS.md`.

## v0.2.89 — Individual message alerts in the sidebar

The expandable Messages menu now shows small, correctly centered teal unread counters beside **Mesh messages** and **Reticulum** independently. The parent Messages row stays uncluttered; the header envelope continues showing the **combined unread total**. Opening one inbox only clears that inbox's count. When OpenRF's tab becomes active again, it immediately checks for new messages on already-enabled transports, reducing delays caused by browser background timer throttling without connecting or transmitting automatically. Counts are session-only, based on genuine inbound events—not guaranteed delivery/read receipts. See `docs/releases/000-099/RELEASE_0.2.89_TESTS.md`.

## v0.2.88 — Dedicated messaging screens and fast LXMF replies

The sidebar **Messages** parent now expands to **Mesh messages** (Meshtastic USB) and **Reticulum** (LXMF LAN/TCP) subpages. Each system has its own inbox and message composer, reducing scrolling on a small screen. The combined teal envelope badge remains, but unread counts are cleared independently when you view the respective inbox; when only Reticulum has unread messages, the envelope opens Reticulum directly. In the Reticulum inbox, **Reply** pre-fills the genuine incoming sender's 32-digit LXMF address and focuses the message composer without sending; **Copy address** writes it to the clipboard or selects it in the recipient field when clipboard permission is unavailable. No automatic network connections, announcements or sends were added. See `docs/releases/000-099/RELEASE_0.2.88_TESTS.md`.

## v0.2.87 — Borderless unread badge

The compact teal header-envelope unread counter is now **borderless**. Its small size, position, teal fill and numeral remain unchanged from v0.2.86, as do the combined Reticulum/Meshtastic unread logic and all transport settings. See `docs/releases/000-099/RELEASE_0.2.87_TESTS.md`.

## v0.2.86 — Smaller, quieter unread indicator

The existing Messages envelope now has a **compact 13px teal unread counter** tucked over its upper-right edge. This retains the combined Meshtastic + Reticulum count from v0.2.85 without the larger amber circle sitting above the icon. The sidebar unread badge matches the teal palette; notification behavior, read state, LXMF transport, private data and the map's intentionally hidden Messages shortcut are unchanged. See `docs/releases/000-099/RELEASE_0.2.86_TESTS.md`.

## v0.2.85 — Incoming-message envelope counter and compact Reticulum layout

The envelope icon and Messages sidebar now show the **combined unread count** for genuine incoming Meshtastic and LXMF/Reticulum messages. Reticulum's read-only inbox poll continues while its operator-enabled process is running even when you are on another page; it never starts a connection or announces/sends anything. Outgoing messages and inbox history present at first observation never increment unread. Opening Messages clears the session-only count; no OS notification, persistent delivery state or message read receipt is implied. The long Reticulum direct TCP option label, interface names and announce timestamps now wrap within narrow panels rather than bleeding off the right edge. See `docs/releases/000-099/RELEASE_0.2.85_TESTS.md`.

## v0.2.84 — Direct Sideband TCP option and live connection diagnostics

**Messages → Reticulum** now has an optional **direct TCP listener on port 4242** (off by default). This can let Sideband on an Android phone connect to OpenRF over the same Wi-Fi when WSL's IPv6 multicast AutoInterface discovery does not cross the host network. Enable the checkbox *before* starting Reticulum; in Sideband choose **Connectivity → Connect via TCP** and enter the Windows PC's actual LAN IPv4 address and port **4242**. A narrowly scoped Windows/WSL inbound firewall exception may be needed; OpenRF never creates one for you. The **OpenRF HTTP API remains loopback-only**. Check the expandable **Connection diagnostics** for actual locally reported RNS interface counters, and remember that an outgoing announce or a connected TCP socket does not prove LXMF delivery. See `docs/releases/000-099/RELEASE_0.2.84_TESTS.md` for setup and tests. Native Sideband/WSL interoperability remains to be verified on the user's devices.

## v0.2.83 — Opt-in Reticulum/LXMF messaging over Wi-Fi/LAN

Messages now contains a separate experimental Reticulum/LXMF workspace. Reticulum is completely off until the operator enables it, and runs in a separate stoppable Linux process. Local identities are stored privately outside Git; direct messages can be queued only when a destination route is known. Missing paths are requested explicitly and shown as **not sent**. Messages are not bridged to Meshtastic or shown as delivered without confirmation. The optional `rns` and `lxmf` Python packages are not required for any of OpenRF's other features. See `docs/RETICULUM_LAN_AND_REPOSITORIES.md` for installation, two-device testing, limitations and review of the three user-supplied project snapshots.

## v0.2.82 — Diagnostics and 5-inch Messages layout

The Meshtastic USB settings panel now provides read-only Linux SDK, serial-path access, and USB link diagnostics. It never probes for radio transmissions, claims a live mesh, or reads unknown firmware details. At approximately 800×480 landscape, the conversation and composer use a compact two-column layout, while narrower portrait screens keep the stacked view. All hardware findings still require checking on a real Raspberry Pi/LoRa node.

## v0.2.81 — Node directory and message status

The Messages workspace now lists locally observed correspondents and allows private nicknames; saved contacts are not a live radio scan. Direct Meshtastic messages can display routing ACK/error responses when the attached radio and Python SDK provide them. A routing acknowledgment does not prove a person read the text. All sending still requires your action.

## v0.2.80 — Easier conversations

Select a conversation and use **Reply to selected conversation** to prefill its direct node and channel (without sending). The composer now counts real UTF-8 bytes and blocks messages exceeding the Meshtastic bridge's 180-byte limit. Inbox polling preserves your reading position on older messages. The existing local privacy, radio connection and relay controls are unchanged. Real radio behavior has not been field-tested for this release.

## v0.2.79 — Smaller, centered header envelope

The header's Messages shortcut now uses a clean envelope instead of the chat bubble. Its artwork is smaller than the hamburger, and both controls share a 42-pixel invisible alignment box, centered vertically with only 2 pixels of inter-button gap on regular pages. Both remain borderless, keyboard accessible, and large enough to tap. Messages is still hidden from the Map header and accessible through the sidebar. No functionality or message data changed. See `docs/releases/000-099/RELEASE_0.2.79_TESTS.md`.

## v0.2.78 — Header and sidebar icon polish

The header's **Messages** and hamburger buttons now have clean borderless styling on ordinary pages. On **Map**, the Messages shortcut is hidden to keep the navigation view uncluttered; the Messages sidebar entry and its unread badge remain available from the menu. The map hamburger remains readable without a border. The sidebar close X is now a centered vector icon with a borderless button, preserving its original tap target and keyboard accessibility. No route, radio or message-handling behavior has changed. See `docs/releases/000-099/RELEASE_0.2.78_TESTS.md`.

## v0.2.77 — Dedicated messaging and separated radio tools

**Messages** is now its own sidebar page. The conversation list appears first, followed by message composition, with USB connection/relay settings and optional private message storage in expandable sections. The header has an always-available message icon; when a connected Meshtastic USB node delivers a new text while another page is open, a local unread count appears on the header and sidebar icon. Reading Messages clears it. Old SQLite history and operator-submitted texts are not counted as new; the app checks the existing loopback inbox in the background without connecting or transmitting automatically. No browser push or account is involved. The indicator is session-only and does not guarantee RF delivery.

The old large **Radio** workspace is now **Radio Receiver** for receive-only RTL-SDR listening, **Messages** for Meshtastic text, and **Ham Radio** for offline CHIRP/Baofeng channel profiles. Copying an imported CHIRP frequency takes you to the independent receive-only tuner. See `docs/releases/000-099/RELEASE_0.2.77_TESTS.md`.

## v0.2.75 — Quiet map taps and USB mesh messaging foundation

An ordinary click/tap on empty map space now **does nothing** in both MapLibre vector and the raster fallback. The **+ Add observation** button is still the deliberate way to open the manual form. Choosing a destination/area on the map and clicking existing observation/camera markers continue to work.

Open **Radio → LoRa mesh messaging** for the first hardware-ready Meshtastic USB integration. The optional Python Meshtastic SDK is loaded only after pressing **Connect USB node** on an actual detected Linux port. With a compatible radio and configured channels, you can broadcast short text, send directly to a node ID, and see decoded incoming/outgoing message status. A **Relay-focused** mode disables OpenRF text sending while the radio's own CLIENT firmware continues normal automatic rebroadcasting; it does **not** configure an obsolete REPEATER role or assert coverage. Nothing transmits without pressing Send, message delivery is never assumed, and the last 100 text records are only in process memory (cleared on disconnect/restart). The UI gracefully reports missing hardware/SDK. See `docs/releases/000-099/RELEASE_0.2.75_TESTS.md` and `docs/MESHTASTIC_SETUP.md`.

## v0.2.74 — Clickable map markers and GPS signal recovery

MapLibre camera-report and clickable saved-survey markers now show a **hand-pointer cursor** on hover; the ordinary map remains draggable, and choosing a destination or area still uses the selection crosshair. Raster camera buttons already have a pointer and retain it.

During explicitly started real GPS navigation, a compact **GPS: waiting / accurate / approximate / signal lost** label appears in the follow card. If the browser stops calling back or an optional GNSS receiver stops supplying genuinely new fixes, the app pauses live turn timing after 15 seconds from the **actual fix timestamp**, clears lane hints and camera approach warnings, stops pending voice instructions, and retains the entire planned route. A subsequent fresh fix resumes accuracy-limited guidance without persisting any GPS history. Demo playback is separately labeled and never counts as live GPS. Details and regression steps are in `docs/releases/000-099/RELEASE_0.2.74_TESTS.md`.

## v0.2.73 — Offline mapped-camera approach alerts

During explicitly started **real GPS navigation**, OpenRF can show a compact warning when you approach a locally stored ALPR, speed-camera or red-light-camera *report* near your selected Valhalla road. Open **Navigation & route preferences → Camera approach alerts** to switch categories on/off, choose 0.25, 0.5 or 1-mile notice distance, and optionally enable spoken alerts (off by default). Choices persist on this browser. Visual alerts default on, but require a fresh, accurate, moving and route-aligned GPS fix; they remain off for DEMO playback and when location quality or direction is unreliable. Each site is announced at most once per navigation session, and speech is suppressed close to a turn. This works with the local, offline camera catalog and does not log GPS history, send positions to third parties, or claim to detect a live camera. Up to 256 mapped reports per route can be considered; missing/dated records and uncertain camera direction are explicitly acknowledged. See `docs/releases/000-099/RELEASE_0.2.73_TESTS.md`.

## v0.2.72 — Keep the route until a replacement is selected

Opening **Where to?**, focusing its destination field, and typing a draft no longer erase a completed route. **Choose destination on map** hides the old route-choice buttons and arms the map while keeping the old route line visible; the old directions, alternatives, and trip-only exclusions are cleared only when a new map point is accepted. Escape cancels the pick and restores the previous route. Choosing an actual address suggestion or committing **Get directions** likewise replaces the route. A comparison with no valid alternative now automatically uses the main route without displaying a redundant **Choose a route** card. Previously selected latitude/longitude strings are handled locally instead of being sent to MapTiler autocomplete, avoiding the HTTP 400 error seen when reopening search. See `docs/releases/000-099/RELEASE_0.2.72_TESTS.md`.

## v0.2.71 — Choose another map destination without closing route cards

Once a road route is displayed, open **Where to?** and choose **Choose destination on map** directly, even when the **Choose a route** card is still visible. Opening the search editor temporarily hides the prior route-review cards; selecting map-pick mode dismisses them and clears the old route, allowing repeated taps for new destinations without a separate X/close action. If you only open and close search without starting a new selection, the old route remains available. The route chooser also handles a single available route without trying to render a missing alternate. See `docs/releases/000-099/RELEASE_0.2.71_TESTS.md`.

## v0.2.70 — Repeated destination selection after multiple routes

After **Get directions**, you can reopen **Where to? → Choose destination on map** repeatedly, including after a second or third calculated route. Re-pressing the pick action keeps the picking state enabled, rather than silently cancelling it. On supported pointer devices, the outer map surface consumes a deliberate pointer release before MapLibre/route overlays can intercept the later click. Mouse/touch drags do not place a destination. Escape or opening destination text search cancels an unfinished pick. Previous route state is still invalidated only when changing destinations, and all saved map and avoidance preferences are retained. See `docs/releases/000-099/RELEASE_0.2.70_TESTS.md`.

## v0.2.69 — Reliable repeated destination selection

After planning one route, you can reopen **Where to? → Choose destination on map** and tap a different point. Map picking now takes precedence over any incomplete road-avoidance selection and can see taps over map overlays; the earlier route and turn list are still cleared when the new destination is chosen. Route preferences and all local RF records remain unchanged. See `docs/releases/000-099/RELEASE_0.2.69_TESTS.md`.

## v0.2.68 — Stable destination-to-route navigation panels

A successful **Get directions** request now closes the expanded destination editor automatically, leaving the compact **Where to?** bar above the Directions summary and route-choice panel. Expanding the editor temporarily hides the route review sheets without deleting the current route. Closing the editor brings them back at measured positions, even after an asynchronous route comparison. Failed geocoding or routing leaves search open so the destination can be corrected. Existing map layout, Valhalla routing behavior, camera avoidance, saved map layers, and private data storage remain unchanged. See `docs/releases/000-099/RELEASE_0.2.68_TESTS.md`.


## v0.2.66 — aligned navigation sheets and pinned export actions

The expanded destination search and Choose a Route popup now share the width and left edge of the Directions sheet. The compact collapsed search field remains unchanged. When Directions is expanded, its route summary and Print/Save HTML/Save JSON buttons remain visible while **only the turn-list body scrolls**. This is a frontend-only adjustment; routing, road exclusions, map layers and private data storage are unchanged. See `docs/releases/000-099/RELEASE_0.2.66_TESTS.md`.

## v0.2.65 — persistent map layers and one-scroll directions

All six survey layers and three camera categories now retain their visibility choices in this browser's local storage. Layer choices are restored before the map and camera components load; camera imports never silently override a hidden layer. Storage disabled/private mode falls back to the current session. Directions now has one scrolling region instead of a scrollable turn list nested inside a second scroll area. The top Directions summary remains sticky, and the panel is kept clear of the right-side controls, even at narrow widths. Map-layer and workspace close glyphs are smaller, centered and borderless. All changes are UI-only; routing and radio capture are unchanged. See `docs/releases/000-099/RELEASE_0.2.65_TESTS.md`.

## v0.2.64 — route choice spacing follows Directions height

The Choose a Route panel now measures the rendered Directions heading and stays below it with a visible gap, even when the heading wraps. It maintains the teal and dashed-amber route selection, existing avoidance preferences, and turn list without changes. See `docs/releases/000-099/RELEASE_0.2.64_TESTS.md`.


## v0.2.64 — safer road-avoidance recalculation and simpler route menus

The five common route preferences (avoid highways, toll roads, ALPR/Flock, red-light cameras and speed cameras) now form one continuous list. The route-choice cards sit below the Directions heading and hide when you expand its turn list. `Leg 1` repetition has been removed. If a road exclusion produces a route with directions that fail to reach the end of its reported geometry, OpenRF keeps the existing complete route instead of replacing it with partial directions. This safeguard is not a substitute for verifying actual road access and signage. See `docs/releases/000-099/RELEASE_0.2.64_TESTS.md`.

## v0.2.64 — direct route avoidance preferences and turn-by-turn road exclusions

Open **Map → Route preferences** (the map gear or **Where to? → Route preferences**). Avoid highways, toll roads, ALPR/Flock camera reports, red-light cameras and speed camera reports from one set of switches. Camera preferences are initially off and are saved locally in this browser; they ask Valhalla for a comparison, not a guaranteed camera-free route.

The advanced **Avoid a particular road or gate** editor is collapsed by default. It shows how many exclusions are active. To exclude a road already in your directions, expand **Directions**, choose **Avoid this road** beside a mapped turn, then select **This trip** or **Save for future trips**. Press **Recalculate directions** to request a new route. The saved list under the advanced editor lets you remove exclusions later. A turn exclusion selects an *on-route point after a junction*, not every segment with the same road name. These exclusions are best-effort and may not account for unmapped private gates, access restrictions, or incomplete camera reports; check real road signs and conditions. Changes never silently switch an active driving route.

Address search provider settings remain accessible under a collapsed **Address search and provider settings** section. No new external service, required account, or map download was added; v0.2.52 map controls and offline map bytes remain unchanged. Do not operate settings while driving.


## v0.2.61 — interactive route choices and avoidance preferences

Open Map → Where to? → Route preferences (or map gear) for camera categories, highways, toll roads and mapped road/gate-point exclusions. When Valhalla finds a camera-aware alternative, compare the selected teal route with the amber dashed alternative and choose using the map or route cards. A georeferenced point is required to exclude a particular road; a typed name alone is not sufficient. Avoidance settings are best-effort, not proof of open gates, closed roads or camera absence.

## v0.2.59 — spoken maneuver prompts and optional lane hints

- **Spoken directions (opt-in):** During a real, user-started GPS navigation session, press **Voice off** in the on-map guidance panel to turn speech on. A browser with Speech Synthesis support is required, and the operating system may need voice files; offline playback depends on which voice is installed. Directions use Valhalla's spoken text when present. OpenRF does not bundle or call a cloud text-to-speech API; some browser/OS speech implementations may still require an internet connection.
- **Conservative spoken alerts:** Speak only with a recent, accurate, moving GPS/GNSS fix. Warn once when about 400 m from the next turn and once within 90 m (if fixes arrive in those windows). Guidance stops speaking when the reported position is stale, inaccurate or off-route; it remains silent in the clearly labeled DEMO mode. A missing turn or voice engine never creates made-up audio.
- **Lane hints, when mapped:** If Valhalla supplies turn-lane data, the guidance panel shows arrows; highlighted lanes reflect mapped route-valid/active designations, not guaranteed lane geometry or current road construction. When lane information is absent, no lane hint is shown. Follow signs and road markings.
- **Remaining-time estimate:** Computes an approximate remaining duration from the original Valhalla route estimate and road progress, labeled **no live traffic**. Real-time congestion, incidents, speed limits, street closures and traffic-aware rerouting are **not implemented**; they would require verified, permissioned live data and internet access.
- Existing camera-aware route comparison, cautious off-route Valhalla recalculation, offline maps and v0.2.52 map controls remain. **Do not interact with the screen while driving.** This release has not been road-tested with a Raspberry Pi, receiver/GNSS or live speech hardware.

### Test steps

Start Valhalla and OpenRF, calculate a Northern California road route, press Start navigation, and tap Voice off to enable spoken turns. Test with accurate real GNSS when safely stationary as a passenger/tester or with controlled recorded positions in a development fixture. Check that absent mapped lanes show no lane chips, that road signs take priority, and that DEMO has no live speech.

The v0.2.58 and earlier sections below remain historical notes; current release status is above.



## v0.2.58 — Valhalla autostart, camera-aware route comparison, cautious GPS rerouting

- Starting OpenRF with `python3 -m openrf` tries to **restart the existing** `openrf-valhalla` Docker container when Docker is accessible. It never downloads road data, builds tiles, creates containers or starts Docker Desktop. Set `OPENRF_VALHALLA_AUTOSTART=0` to disable. `--doctor` remains available from `tools/setup-valhalla-wsl.sh`.
- A local Valhalla road plan includes a proximity report of existing **source-labeled, reported** ALPR, red-light and speed camera points within roughly 120 m of the route. This is not proof cameras are currently operational, facing the travel direction, or fully mapped.
- Open `Map > Get directions > Directions > Compare camera-aware route`. Select camera types; OpenRF compares a normal route with a **user-requested** Valhalla alternative that avoids up to eight nearby camera-mapped road locations. You must explicitly select an alternate route. An alternate route may be longer or unavailable; road restrictions and safe driving take precedence.
- Only during actively started navigation, three or more **fresh, precise, moving** off-route fixes over at least five seconds can trigger local route recalculation, with a 45-second retry cooldown. The in-memory session does not save a GPS trail. Approximate/stale/stationary positions never trigger a reroute; multi-stop trips require deliberate replanning rather than silently skipping stops.
- If you explicitly selected a camera-aware route, recalculation compares it again and reports when a camera-aware alternative is unavailable. It does not guarantee camera-free travel.
- This is **not** full voice navigation, lane guidance, traffic-informed routing, lane/speed-limit enforcement, or an independently verified field-GPS implementation. Do not interact with OpenRF while driving.

For Windows PowerShell after a restart: `wsl -d Ubuntu -- bash -lc "cd /mnt/c/projects/OpenRF && python3 -m openrf"`


OpenRF is a local-first, open-source RF and geographic investigation platform intended for **WSL development now and a self-contained Raspberry Pi field instrument later**. The previous Android v0.1.6 source has been preserved under `legacy/android-v0.1.6/` but is no longer the primary application.

**No external RF sensor is required to run the interface.** Scanner signal history shows only manually saved records and explicitly labeled synthetic demonstrations. On a supported native Linux host, a separately requested NetworkManager Wi-Fi access-point list can display real but potentially cached results temporarily; this functionality has not been tested with physical RF hardware. Hardware inventory is real and read-only; detecting a Linux network adapter is not proof that a scanner driver is ready. GPS coordinates belong to the observer/survey position, not an inferred transmitter position.

## Install/update via the existing Windows updater

1. Download `OpenRF-v0.2.75.zip` into Windows Downloads.
2. In PowerShell (from any folder), run:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\projects\OpenRF\Update-OpenRF.ps1'
   ```

3. The local updater installs to `C:\projects\OpenRF`, creates a Git commit of managed paths, and pushes by default. Its output still says **"Android APK workflow"**, because that wording is hardcoded in the reserved updater. The actual trigger is `.github/workflows/openrf-linux.yml` instead. The old Android workflow is intentionally retired; **no Android APK is produced by this release**.
4. Run from the Ubuntu terminal:

   ```bash
   cd /mnt/c/projects/OpenRF
   python3 -m openrf
   ```

   Or run from Windows PowerShell:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\projects\OpenRF\Start-OpenRF.ps1'
   ```

5. In a **Windows browser**, open **http://localhost:8765**. Keep the Ubuntu/PowerShell terminal open while using OpenRF; press Ctrl+C to stop.

No Python packages or virtual environment are required. Python 3.11 or newer is recommended; the supplied WSL Python 3.14 works with this standard-library backend.

## v0.2.55 — traffic camera awareness and your Baofeng memories

**Camera layers:** Open **Map → bottom-right Layers**. Wi-Fi/BLE/RF/cellular/manual observations and ALPR/Flock/red-light/speed camera switches now share the same toggle grid. Camera management appears directly below the toggles (no second accordion), with spaced Reload and Import buttons. Camera switches start off; no locations or external queries are enabled automatically. Optional **Import OSM / DeFlock ALPRs in view** sends the map's *chosen bounding box* to the public OpenStreetMap Overpass API, fetching **only ALPR-tagged positions inside that area** rather than downloading an entire national FlockHopper snapshot. Reports remain `COMMUNITY_MAPPED` (not verified and not proof of operation), are cached to private SQLite for offline use, and do not upload RF scans or travel history. Zoom in for better results; external service availability and data completeness vary. Red-light and speed categories still accept manual sourced entries; alerts and avoidance routing remain future work. See [v0.2.55 tests](docs/releases/000-099/RELEASE_0.2.55_TESTS.md).

**Baofeng channel lists:** On the **Radio** page, open **My Baofeng channel lists**. Connect your UV-5R or BF-F8HP using your existing two-pin USB programming cable with CHIRP on Windows. Use CHIRP to **Download from Radio** and **File → Export to CSV**; then select that CSV in OpenRF. It saves a local, read-only channel-list profile. Selecting **Copy to RTL-SDR tuner** only fills a separate receiver tuning form; it will never program or control either Baofeng. The USB programming cable does *not* carry received audio, and this release adds no radio transmission or CAT controls. No hardware is needed to test importing a CSV.

All imported camera and channel records stay in Ubuntu's existing private SQLite DB, not in ZIP/Git. Export/backup that database privately if important. The v0.2.52 map styling stays unchanged.

## v0.2.53 — Receive-only Radio workspace (short playback, not live)

- New **Radio** sidebar workspace provides a MHz frequency field, NFM / AM / mono WFM mode selection and illustrative preset buttons. **No receiver is started automatically**: press **Receive short sample** to request 5, 10 or 15 seconds of local RTL-SDR demodulated PCM audio; after completion the audio can be played from the browser's built-in player. **Stop** discards an incomplete sample. This is **not live streaming, a transmitted signal, a station identification or a verified audio reception**.
- The backend optionally invokes a separately installed Linux `rtl_fm` utility with strictly validated arguments and a bounded receive process, makes a mono WAV **in server memory only**, and serves just that sample via an unguessable local URL while the server is running. It is replaced by the next attempt, lost on restart and never automatically written to disk, attached to GPS, added to investigations or uploaded. The user can choose to save audio manually using browser controls outside OpenRF; local laws and privacy obligations still apply.
- Receiver availability is **not** established by the mere presence of `rtl_fm`. Real reception needs a compatible Linux-accessible RTL-SDR device, antenna and correctly chosen tuned frequency. USB passthrough is normally required in WSL. A valid audio file may contain silence or noise. No transmitter, PTT or radio CAT integration exists. Frequency input range is a conservative software guard, **not actual hardware coverage**.
- Radio and rtl_power spectrum sweeps cannot start at the same time from OpenRF. New API endpoints: `GET /api/radio/status`, `POST /api/radio/start`, `POST /api/radio/stop`, `GET /api/radio/audio/<sample-id>.wav`, all loopback-only. No database migration, automatic scans, cloud services or Python dependencies. The v0.2.52 map appearance and navigation controls are unchanged. See [v0.2.53 tests](docs/releases/000-099/RELEASE_0.2.53_TESTS.md).

## v0.2.52 — Unified borderless map controls

- Collapsed **Where to?** search and floating hamburger are **40px high** and share a top edge. The hamburger is smaller, with a borderless dark-teal surface like the existing bottom-right +/layers controls. Expanded search behavior is unchanged.
- The four right-side map tools (below the recenter button) and the top-right **zoom, compass and center-on-my-location** MapLibre controls use the same dark, borderless surface and teal icon tint. The raster fallback buttons also match. All tool actions and keyboard focus states remain functional. Attribution and installed offline maps are unchanged.
- No navigation/routing, geocoding, RF scanning, GPS acquisition, API or database logic was changed. See [v0.2.52 tests](docs/releases/000-099/RELEASE_0.2.52_TESTS.md). Physical Raspberry Pi and real map tiles were not tested.

## v0.2.51 — Map overlay tools and selected destination action

- The 800×480 map remains full-height. The old **Tools ↓** scroll shortcut has been replaced with **four floating left-side icons** for Trip planning, Map settings, GPS-linked survey points, and Offline maps. Each opens a scrollable panel over the map with the **existing live controls**; data and event handlers are not recreated or cloned. Layers/scan and manual observation buttons remain lower-right. Press ×, Escape, or the selected icon to close a panel. During active navigation the tool rail hides.
- **Choose destination on map** hides the expanded search to make room for the map. A successful tap displays a small **Destination selected** card with **Get directions**, **Change pin**, and (only after a confirmed local Valhalla road route) **Start navigation**. The same route handler and safeguards are reused. A failed route remains a direct-line *reference only* if locally available; the UI does not claim road directions without Valhalla.
- MapTiler HTTP errors distinguish invalid requests/queries (**400**), key authorization (**401/403**), rate/quota (**429**), and other upstream failures. These diagnostics do **not** independently verify your MapTiler account, key, or live network availability. Address text is external only when online lookup is enabled; key remains outside the ZIP.
- New isolated Chromium viewport tests at 800×480, 390×844 and 1450×900 check the tool rail, panel navigation, non-scrolling overlays, and selected-destination action. Physical Pi touch, real map tiles, GPS and external geocoding have not been verified. Details: [v0.2.51 tests](docs/releases/000-099/RELEASE_0.2.51_TESTS.md).

## v0.2.50 — Map-first layout replaces Focus Map

- **Map is now full-height by default**, including the planned 800×480 landscape screen. The extra Focus Map / Exit focus toggle is removed. On compact screens, the hamburger floats at top-right over the map; desktop retains the persistent sidebar. Secondary map managers remain available below the map, rather than being hidden by a special mode.
- Destination search starts as one **Where to?** bar at top-left. Tap it to show the original address/saved-place lookup, map-pin selection and Get directions / Start navigation actions. Close search or press Escape to return to the unobstructed map without clearing your typed destination or route. This is just a view state—no scans or extra geolocation requests are made by opening/closing it.
- A small **Tools ↓** button at the bottom of the map scrolls to trip planning, offline maps, map settings and survey utilities beneath the full-height map. It is hidden during driving guidance to reduce distractions. Floating layers, manual observation controls, map attribution, zoom/location controls, and navigation HUD remain in place.
- No added dependencies, server API endpoints, database migrations, camera routing changes, automatic RF scans, or cloud uploads. Tested CSS/browser controls on 800×480, 390×844 and 1450×900; **live MapLibre tiles and Raspberry Pi touch hardware were not verified**. See [v0.2.50 tests](docs/releases/000-099/RELEASE_0.2.50_TESTS.md).

## v0.2.49 — Five-inch landscape usability

- **Map → Hide / Find destination** collapses the large destination overlay to a one-tap button while preserving entered destination text and active route planning state; the map stays navigable. **Map → Focus map** reduces the header and temporarily hides lower-page panels without deleting or changing any data; exit to access map downloads and all other tools. Designed for **800×480** landscape as well as narrow mobile and desktop displays. No scan or location permission is started by either control. See [test guide](docs/releases/000-099/RELEASE_0.2.49_TESTS.md).
- **Future ham-radio proposal**: [amateur radio roadmap](docs/AMATEUR_RADIO_ROADMAP.md) describes an optional receive-only RTL-SDR tuning/audio stage and possible read-only CAT integration with an owned ham transceiver. **As of v0.2.53, short receive-only RTL-SDR audio samples are implemented when hardware/tools are present; continuous listening, ham transceiver CAT and all transmission remain future work.** Do not confuse `rtl_power` spectrum capture with a ham transceiver.

## v0.2.48 — On-demand recorded frequency history across saved SDR sweeps

- **Spectrum → Review & compare frequency bins → Recorded frequency history** now shows an on-demand historical comparison for one **exact frequency-bin center** (up to 1 Hz precision) across as many as **16** most recent completed saved RTL-SDR recordings, optionally filtered by investigation. By default comparisons require identical requested start/stop/step settings; no interpolation is applied. Individual capture records are fetched only when the operator presses Analyze; no new scanning or external service is used.
- A compact historical capture-order chart and table show per-capture arithmetic mean reported dB, bin sample counts, host capture-start UTC, optional investigation association, and browser-reported observer fix *accuracy only*. Rows with no exact bin, unreadable data, or incompatible tuning (when checked) are excluded and counted, **not shown as zero**. The chart uses capture order, not uniform time intervals.
- **Export history CSV** is optional and **omits all observer latitude/longitude** (and never implies transmitter location). Values are not calibrated dBm; gain, receiver identity, antenna configuration and CSV frame timestamps remain unverified. This read-only feature requires preexisting completed recordings; DEMO and uncompleted captures are excluded. No database changes, receiver hardware access, background process or new dependency. See [test guide](docs/releases/000-099/RELEASE_0.2.48_TESTS.md).

## v0.2.47 — Fresh browser observer location for short RTL-SDR captures (OFF by default)

- **Spectrum → RTL-SDR receiver capture** has an optional unchecked **Request a fresh browser location for this sweep** checkbox and an optional **Link to active investigation** selector. When enabled, pressing **Start short capture** first requests a one-time browser geolocation fix with age and reported accuracy; stale, denied and invalid fixes **cancel the capture** rather than silently dropping location. No background GPS watch, tracking or automatic scan is added. Linking a sweep to an investigation records the association in the private capture metadata (it is not a new observation row or part of existing SQLite-based session counts).
- Only **successfully completed** `rtl_power` sweeps with an explicitly attached location become **SDR survey sites**; failed/stopped captures and old unlocated captures never appear on the map. Location represents the operator's *browser location at sweep start*, not verified GPS antenna position or transmitter position. `rtl_power` dB remains uncalibrated and per-row CSV timestamps have unverified timezone.
- **Map → Recorded SDR survey sites** below the map offers an off-by-default layer of pink observer-position markers, optional investigation filter, and explicitly requested precise-coordinate GeoJSON export. The Spectrum panel also offers a site GeoJSON export. The map displays points only—no emitter heatmap, route history, location inference, or synthesized signal reading.
- Local API: `GET /api/sdr/survey/sites` and `GET /api/sdr/survey/sites.geojson` (optional `?session_id=<active-or-completed-id>` for past associated sweeps). No new runtime dependencies, database schema changes, required accounts, uploads or receiver drivers. Existing offline maps, Wi-Fi/BLE/serial discovery, navigation, captures, spectrum comparison and Android archival work are preserved. See [v0.2.47 test guide](docs/releases/000-099/RELEASE_0.2.47_TESTS.md).
- **Limitations:** The WSL browser may report an approximate desktop position or no location; exact coordinates remain local until an intentional export, but exported GeoJSON can reveal survey sites. No physical receiver, Raspberry Pi touchscreen or live GNSS device was tested.

## v0.2.46 — Offline SDR frequency-bin analysis and exact-bin comparisons

- **Spectrum → Review & compare frequency bins** now shows the strongest non-adjacent frequency bins by mean reported dB in the selected display range, and the median reported level across distinct bins. The values are *arithmetic averages of reported dB* across the loaded CSV's historical frames (not calibrated power or transmitter detection). The current frame slider still shows individual frames; analysis spans all loaded frames.
- Expand **Compare with an earlier capture or CSV** to select a separately saved `rtl_power` capture or a locally chosen baseline CSV, then press **Compare loaded vs baseline**. Comparison uses matching frequency-bin centers to 1 Hz and refuses incompatible grids or insufficient overlap: no interpolation or fabricated values. It reports shared-bin counts, differences (current minus baseline), largest non-adjacent changes and a CSV export. Both inputs remain private; selected local files are parsed inside the browser and never uploaded.
- The comparison is read-only, explicitly cleared if the displayed file or frequency range changes, and clearly marked **SYNTHETIC DEMO** if artificial data is involved. Reported bin differences can reflect gain, antenna, receiver differences, clock, noise or environment; they do not establish transmitter identity, location, strength in dBm, or a signal's legal classification.
- No new receiver module, scanning automation, API endpoint, runtime dependency or database schema migration. Captures remain opt-in bounded `rtl_power` requests; Wi-Fi/BLE/USB, investigations, maps/navigation and archived Android sources are preserved. See [v0.2.46 test guide](docs/releases/000-099/RELEASE_0.2.46_TESTS.md). Physical receiver, Pi, touch layout and GitHub CI remain unverified.

## v0.2.45 — Receiver-index-0 RTL-SDR short sweeps (NO AUTO SCAN)

- **Spectrum** now has an opt-in 5–30 second `rtl_power` capture control. It runs only after **Start short capture** is pressed; it never scans on startup or when Hardware inventory refreshes. **Stop capture** terminates the worker; partial or failed output is never presented as a successful measurement. A second capture is refused while one is running.
- Requires a Linux-visible compatible RTL-SDR receiver and `rtl_power` installed **in Ubuntu/Raspberry Pi OS**. The UI will disable Start if `rtl_power` is missing, but a visible executable alone does **not** establish hardware. The local software input guard is 24–1766 MHz, 25–500 kHz bin steps and at most 2048 nominal bins. These bounds are not guaranteed receiver coverage; receiver index 0 is assumed, not identified.
- Completed, validated `rtl_power` CSV recordings are stored under the private local data directory next to the active SQLite database (default `~/.local/share/openrf/sdr-captures/`). They remain outside the Git repository, source ZIP and observation database. Operators can review, download or delete captures. Limit: 50 capture metadata records (including failures) until old ones are deleted; each completed CSV is at most 2 MB.
- Captures become **RECORDED · NOT LIVE** after the bounded process finishes. No streaming waterfall, continuous monitoring or automatic RF interpretation. CSV row time zones remain unverified; power is uncalibrated `rtl_power` dB, not dBm. No receiver serial identity, source location, device type or direction is inferred.
- Legacy import of a selected local CSV and clearly labeled synthetic DEMO remain separate, browser-local features. No automatic upload, external service, database migration, mandatory new Python package, telemetry, SDR transmitter, or LAN access is introduced.
- The HTTP endpoints `/api/sdr/capture/start` (POST), `/api/sdr/capture/stop` (POST), `/api/sdr/capture`, `/api/sdr/captures`, `/api/sdr/captures/<id>.csv` and DELETE for a saved ID remain loopback-only; the backend validates settings, restricts file IDs and invokes a bounded subprocess without a shell.
- **To check optional tooling in Ubuntu:** `command -v rtl_power`. If not installed and you plan to connect a compatible receiver later, Ubuntu's `rtl-sdr` package typically supplies it (e.g. `sudo apt install rtl-sdr`). Under WSL the USB receiver must be explicitly passed through to Linux; native Windows detection is not sufficient. No real dongle was connected for this release.
- See [v0.2.45 tests and limitations](docs/releases/000-099/RELEASE_0.2.45_TESTS.md).

## v0.2.44 — Unified read-only hardware management

- Open **Hardware** to see a newly integrated connection overview for Wi-Fi, Bluetooth LE, USB Serial v1, SDR, GNSS, Sub-GHz, cellular and radar/laser. Each status lists only the supporting inventory/prerequisites and an appropriate next step; USB probes can be stale, failed or disconnected.
- **Refresh inventory** updates the overview and previously available detailed hardware diagnostics. This action only reads local Linux inventory and prior user-initiated probe status. It does not initiate RF scans, radio transmissions, live SDR sampling, GPS logging or uploads.
- No verified live receiver is implied by interface discovery, USB descriptors, BlueZ/nmcli tooling or a prior USB handshake. **Spectrum** remains a browser-local historical `rtl_power` CSV viewer / synthetic DEMO, not a live RF capture application.
- See [release tests and limitations](docs/releases/000-099/RELEASE_0.2.44_TESTS.md). No physical RF hardware or Raspberry Pi tests were performed when packaging this release.

## v0.2.43 — Field-survey planning and evidence dashboard (NO AUTO SCANS)

- Under **Sessions → Start field survey**, name a private investigation and choose a *planned* receiver: Linux Wi-Fi, Bluetooth LE, USB serial, offline SDR CSV, manual, or none. Record a site label, objective and notes. These values **do not prove any device is connected, transmitting or capturing**. Editing the plan cannot overwrite recorded hardware identity, signal quality, frequency or timestamps.
- An active survey panel shows only real database totals: saved observations, non-DEMO observer-coordinate records, SENSOR entries, one-shot scan snapshots and user-created waypoints. Older session records are migrated additively, with their receiver marked **Unassigned** rather than guessed. Starting a session does not start scanning, automatic GPS logging, background jobs or uploads.
- **Open receiver workspace** links to Analysis, Hardware, Spectrum or the map as appropriate. Wi-Fi, BLE and USB scans still require user action and each Save operation is explicit; saved records link to an active investigation as in previous versions. **Offline SDR CSV files remain local, read-only analysis and do not become observations.** A browser location is an observer position, never a transmitter estimate.
- Printable/JSON investigation reports now include the survey plan and clearly say it is a user statement, not verified hardware evidence. Notes can contain sensitive information; review before sharing. Stored raw records and private local configuration are outside Git and release ZIPs.
- Tests: 167 Python tests, 22 JS suites in the software environment, fresh ZIP extraction/regression, additive SQLite migration, HTTP endpoint validation and browser UI structure. Actual RF hardware, field GNSS, Firefox layout and GitHub CI are **not verified**. See [release test guide](docs/releases/000-099/RELEASE_0.2.43_TESTS.md).

## v0.2.42 — Offline SDR spectrum/waterfall foundation (NO LIVE RF CAPTURE)

- **Spectrum** is a new navigation page containing a responsive frequency-spectrum plot and chronological waterfall. It reads only a user-selected local `rtl_power` CSV; the file stays **inside the browser**, and the backend does not accept uploads or save those bins to SQLite. A slider lets you inspect historical frames. From/To MHz fields change the display only, not receiver tuning.
- **Load synthetic DEMO** exercises the display with artificial spectrum peaks. DEMO is conspicuously labeled, never a measured live signal or investigation observation, and Clear removes it from memory.
- Reported `rtl_power` bins are labeled **dB, not calibrated dBm**; the CSV timestamp's time zone is **unverified**. Invalid, overlarge, and malformed rows are rejected; frequency ranges and collection characteristics are never inferred from an absent receiver.
- New read-only `GET /api/sdr/status` reports offline-file support, optional installed `rtl_power`/`rtl_test` tools and an explicit future receiver-driver contract. Hardware and sensor registry show tooling as **unverified**, not a connected SDR; no subprocess captures or RF transmissions occur.
- Preserves Wi-Fi/BLE one-shot scans, GNSS/Valhalla/DEMO navigation, offline maps, saved investigations and Android archive without any database migration or extra dependency. See [v0.2.42 tests](docs/releases/000-099/RELEASE_0.2.42_TESTS.md). Testing was software-only; no RTL-SDR/HackRF, genuine CSV data or Pi hardware was available to verify measurements.

## v0.2.41 — Multi-location saved wireless survey

- Tap a saved Wi-Fi/BLE/RF/cellular observer marker, and select **Compare saved readings at multiple locations** under a compatible signal-history series. The Layers inspector shows a chronological graph and time-stamped sample list; the map highlights only the receiver's saved sample positions. It never estimates a transmitter location or draws a travel track.
- Compatibility is strict: identifier, source device, hardware identity, source type, frequency, and measurement type/unit must match. A measurement is not "live" just because it is mapped.
- Review the recorded accuracy for each sample and the count of consecutive sample pairs whose *reported* accuracy circles don't overlap. Those are not proof of direction or separation.
- An explicit **Export sample CSV** action prompts before including exact survey coordinates. Nothing uploads automatically. Local rasters and MapLibre vectors both display the saved sample highlights.
- To collect new multi-location evidence: deliberately run a real one-shot Wi-Fi or BLE scan on a supported Linux receiver, explicitly save with a recent browser observer fix, move to a new location and repeat. No continuous collection, fake readings, background GPS history, or new database migration.
- See [v0.2.41 tests](docs/releases/000-099/RELEASE_0.2.41_TESTS.md); no physical Wi-Fi/BLE scanner, real receiver travel or Firefox field test verified here.

## v0.2.40 — Wireless map inspection, separate signal units and historical context

- **Map → Layers:** select **Marker colors**: category, recorded RSSI (dBm), or Wi-Fi signal **quality (%)**. Metric displays are independent; a missing or inapplicable measurement is gray, never guessed. Category colors remain available. DEMO records are excluded unless the operator explicitly enables them (orange, distinctly historical). These markers show only **saved observer coordinates**; they are NOT estimated RF transmitter locations, coverage or a heatmap.
- Optional **Saved records** filters: all dates, last 24 h, last 7 days, last 30 days. Invalid/future timestamps cannot appear as recent data. Filtered records are hidden **only from the map**, not deleted from SQLite or source investigations.
- **Inspect a saved mapped point** by tapping its vector/raster marker or from **Saved wireless readings on this map**. The panel displays its actual time, source, device, recorded metrics, optional reported location accuracy, and historical readings from the **same identifier, hardware, frequency, source and unit**. History and earlier/later medians are explicitly descriptive, not transmitter distance or direction.
- The existing map sheet now shows both **temporary Wi-Fi and BLE** one-shot results. Explicit Scan BLE once requires Linux BlueZ and a visible compatible controller. Results are NOT automatically mapped, geolocated or saved; existing server-issued BLE receipts still guard a user-selected Save.
- Pure `openrf/static/survey_map.js` provides read-only filters and graphics contracts, served only on the local loopback API. No new Python dependencies, external network requests, database migrations or tracking. Existing Valhalla, offline Dark/Light maps, printable directions, GNSS beta, BLE/Wi-Fi drivers and Android archive remain intact.
- See [v0.2.40 tests](docs/releases/000-099/RELEASE_0.2.40_TESTS.md). Real Linux Wi-Fi/BLE hardware scans and actual Firefox/Raspberry Pi map interactions are **not verified** in the build environment.

## v0.2.39 — Read-only Linux Bluetooth LE discovery (user-started)

- **NEW in Analysis:** Press **Scan nearby LE devices once** to request a bounded 8-second `bluetoothctl --timeout 8 scan le` on a Linux-visible Bluetooth controller and responsive BlueZ daemon. OpenRF never pairs, connects, advertises, or runs scans in the background. WSL without USB controller passthrough displays **unavailable**, not a made-up empty scan.
- Shows BlueZ LE device-event names, Bluetooth addresses (which **may rotate/randomize**), and **RSSI dBm only when BlueZ supplies it**. The retrieval timestamp is not proof of exact advertisement time, and cached BlueZ properties are possible. No frequency, device position, stable person identity or distance is inferred.
- Results are ephemeral until explicitly selected. **Save** accepts only a short-lived server scan receipt and an address that BlueZ actually reported, then stores a SENSOR/BLE observation with source controller, reported RSSI if any and optional *observer* location at the time of scan. No automatic map pins, history, or observations. A saved observation is visible in Saved and appears on the map **only** with an explicitly attached observer coordinate.
- The Hardware sensor registry distinguishes **ready on demand** when a Linux controller/BlueZ is visible from **unavailable**, and continues to label actual scanning as user-triggered only. There is no claim that ordinary Windows Bluetooth is exposed through WSL or that scans were physically verified here.
- Retains Wi-Fi one-shot scans, custom MapLibre Dark/Light maps, Valhalla, offline directions, navigation DEMO, manual survey, reports, and Android archive. No required Python libraries, private data migrations or credentials.
- See [v0.2.39 test plan](docs/releases/000-099/RELEASE_0.2.39_TESTS.md).

## v0.2.38 — Wireless discovery foundation and settings gear fix

- Map settings gear remains a small control at **bottom-right** next to Add and Layers even while open; close popup with a separate **X** or Escape. The bottom-left map attribution info remains unchanged.
- One-shot NetworkManager Wi-Fi scan displays the reported BSSID, frequency, band, channel, security, mode, advertised AP rate and signal **quality %**, with band and SSID/BSSID filters. It does not invent RF hardware, RSSI/dBm, accurate AP distance or transmitter locations. Requires a compatible Linux-visible Wi-Fi adapter and nmcli. Survey saving still requires the actual server scan receipt.
- Linux Bluetooth readiness checks hci controller visibility and BlueZ responsiveness. **No BLE device scan** or nearby-device tracking is implemented yet.
- Fix serial HTTP probe/snapshot lock ordering that can cause an intermittent CI failure. This is a code-level fix, not confirmation of a successful GitHub run.
- All existing custom Dark/Light maps, Valhalla routing, offline road/tile resources, navigation DEMO, observation records and Android archive remain in the source. No SQLite migration. See [v0.2.38 test plan](docs/releases/000-099/RELEASE_0.2.38_TESTS.md).

## v0.2.37 — Real code: planned directions headline and opt-in DEMO route drive

- **Main turn banner**: even with coarse desktop location, OpenRF now displays the first planned Valhalla instruction as the headline, with the **Planned** label and the approximate-location warning underneath. Live timing is still withheld until suitable real moving GNSS is available; route plans and printable sheets work without GPS.
- **Test on your computer:** Get directions for a destination within the local Valhalla road graph, press Start navigation, expand **Test route (DEMO · no GPS)**, then Play DEMO. Pause/Resume/Stop and 1×/5×/20× playback let you watch a distinctly orange **DEMO** vehicle follow the actual calculated road line while the upcoming maneuver changes. The browser GPS dot is hidden only while DEMO is active. This is **not live navigation**.
- The DEMO movement speed is a fixed virtual 35 mph × the selected multiplier, regardless of real speed limits. Its map pitch, look-ahead position, and bearing are simulated from road geometry, not a measured vehicle heading. No demo points are saved or sent to server APIs. Playing DEMO stops browser GPS acquisition and local GNSS polling until navigation is deliberately restarted.
- Real browser GPS is still limited by its reported precision (~±100 m on the current WSL desktop). Automatic rerouting, real spoken turns, traffic and reliable in-vehicle maneuver timing are not implemented. **Do not use this release as live driving guidance.** See [v0.2.37 testing](docs/releases/000-099/RELEASE_0.2.37_TESTS.md).
- No migration, hardware claim, new Python dependency or changes to the installed Northern California Valhalla data. The map, RF tools, reports, exports and archived Android source are preserved.

## v0.2.36 — Route-oriented follow view on desktop without false GPS heading

- **Fixes desktop follow-camera behavior:** Starting navigation immediately enters a tilted, route-perspective view at the real Valhalla road plan's start, clearly labelled as a *planned route perspective*, not the device's location. With a recent browser position near the route (even ±107 m), it shifts the camera to that **reported position** and orients the camera along the *planned road*, while explicitly saying that this does **not** establish actual vehicle heading or precise turn timing.
- With verified **accurate, moving** GPS with real heading, the camera uses measured heading instead, tilts/zooms and displays upcoming maneuver distance. An approximate fix always shows **planned (not current)** turns rather than live turn timing; no fake movement or GPS readings are produced.
- Manual dragging suspends automatic camera updates to avoid Rural Route-style snapback; tapping the map's crosshair resumes camera following. Stale fixes, far-away routes and missing GPS remain accurately labelled; nothing is saved or uploaded.
- In raster fallback mode the map can recenter but cannot rotate or pitch; MapLibre is required for the route-oriented camera. The user must have a real confirmed Valhalla ROAD_ROUTE before entering navigation. No voice guidance/automatic rerouting yet. Real Firefox and GNSS road tests are pending.
- No new Python dependencies, database migration, map tiles, credentials, or sensors. See [v0.2.36 testing](docs/releases/000-099/RELEASE_0.2.36_TESTS.md).

## v0.2.35 — Planned turns, GPS follow and optional local gpsd bridge

- Start navigation shows the **next planned turn** even when the browser provides a coarse/stale position, clearly marked **planned (not current)**. The expandable numbered turn list is accessible within the driving view. Only fresh and sufficiently accurate positions advance live turn timing.
- Optional **local read-only gpsd** bridge for Linux/Raspberry Pi (`127.0.0.1:2947`, `?WATCH`/`?POLL`). It is queried only during explicitly started navigation, stops when the user stops or leaves the Map, does not persist location records, and reports device, UTC timestamp, fix age, horizontal accuracy estimate, course and speed if available. Missing/stale/unknown accuracy is not treated as a valid fix. The browser remains the fallback.
- With a real, accurate, **moving** position and heading, the map keeps the driver below center in a tilted heading-up view; approximate desktop browser positions still use a broad north-up view. GPS follow remains a **beta**, not verified vehicle navigation; no spoken turn alerts, automatic reroute or road-level guarantees.
- Existing Valhalla routing, printable route sheet, offline vector maps, RF investigations and saved observations remain intact; no new dependencies or database migration. See [v0.2.35 tests and optional gpsd setup](docs/releases/000-099/RELEASE_0.2.35_TESTS.md).

## v0.2.34 — Map overlay, drivable directions, and opt-in GPS-follow beta

- The destination search form now **overlays the Survey Map** instead of pushing it downward. **Get directions** calculates a planned road route first. Only a confirmed local Valhalla **ROAD_ROUTE** enables **Start navigation**.
- **Start navigation** asks the browser for continuous high-accuracy positions *only after the user presses it*. It offers a follow-camera (zoom ~16.5, pitch 42°, device heading when movement is reported) and a prominent next planned Valhalla maneuver. The browser coordinates are held only in temporary process/browser memory; **no GPS trail is saved or uploaded**. Stop ends the browser geolocation watch; leaving the Map page also ends it. Poor or stale fixes pause maneuver guidance. This is **experimental GPS-follow assistance, not tested active turn-by-turn navigation**: no voice, lane guidance, reliable positioning, traffic, road-closure updates, or automatic rerouting. Do not adjust the screen while driving.
- A **small solid red destination pin** remains movable on the map. It can also be dragged after picking a complete street address or generating a road route. Moving it discards the old route; press **Get directions** again before following the new endpoint.
- When local Valhalla cannot calculate a route to a very distant location (e.g. Alabama from Northern California), OpenRF reports missing road routing coverage and **does not draw a misleading interstate direct line**. Valhalla's regional `.osm.pbf` road graph is entirely separate from the online/offline visual MBTiles. The existing `setup-valhalla-wsl.sh` installs **Northern California only**. Nationwide routing requires expanded, validated road data and appropriate Docker resources, **not just a change of basemap**.
- Runtime OpenRF Dark and Light styles add zoomed-out **country labels** from the online OpenMapTiles `place` source when provided. The approved JSON files remain unchanged; the offline Amador/Calaveras tile package does not cover the whole U.S. and cannot guarantee country labels at continental zoom.
- MapTiler/Photon/Census geocoding and opt-in privacy remain unchanged. **True live early address autocomplete** still needs a working configured provider and network; regional offline street-name hints do **not** verify house numbers.
- Maps, SQLite records, surveys, wireless discovery, GPS waypoint capture, investigations, reports, archived Android code, and local Valhalla installations are preserved. No SQLite schema migration or additional Python dependencies.
- See `docs/releases/000-099/RELEASE_0.2.34_TESTS.md` for WSL testing, privacy and hardware limitations.

## v0.2.31 — Approved OpenRF Maps integration

- Integrated **OpenRF Maps v0.1.11** into the existing Linux application (no replacement or duplicate map UI). **OpenRF Dark is the default**, and **OpenRF Light** is available in Map settings; both original approved JSON files remain byte-for-byte intact, and their empty standalone preview overlays are removed only from a served copy.
- The main Python HTTP server now serves the **bundled Amador/Calaveras vector MBTiles** (5,703 map tiles), offline Noto Sans glyphs, and the local MapLibre runtime. No second preview server or new account is required. Bundled regional tiles occupy ~25 MiB uncompressed; only the local map itself is distributed, not the full Northern California Valhalla source or private data.
- Under **Map settings**, choose **Use offline regional vectors** to switch from OpenRF's online vector source to local tiles without resetting surveys, pins, routes or the browser location. Offline map data is available only in the declared region; **outside this area, local tiles are missing**. The older raster package/coordinate fallback remains intact and separate.
- One-tap **Choose destination on map** still restores ordinary map panning after placement. You can now **drag the teal destination pin** to adjust the destination before starting navigation; the address/coordinates update and any stale route preview is invalidated. Dragging never records a survey observation or background GPS track.
- Added opt-in-free, **offline regional OSM street-name completions** once a house number and at least two street-name letters are typed (for example, `25005 State`). They fill only a possible **road name**, not an address match; **the house number is NOT verified**. Complete address matching via Census (approximate, after online opt-in), configured MapTiler/local Photon typeahead, and local Valhalla road routing remain unchanged. No invented address coordinates or invented driving routes.
- Map credits remain accessible. Data: © OpenStreetMap contributors (ODbL), Geofabrik-derived regional source, OpenMapTiles-style output; MapLibre and glyph notices are recorded under `docs/OPENRF_MAP_STYLE_NOTICES.md`. Select a compatible open-source license before any public distribution.
- See `docs/releases/000-099/RELEASE_0.2.31_TESTS.md` for WSL checks, test coverage, limits, and instructions for installing an updated regional vector archive in private local storage.

## v0.2.28 — U.S. destination matching and local Valhalla setup

- **Start navigation** now takes its own full-width row below the opt-in search checkbox.
- Photon and MapTiler address queries are limited to the United States. Photon street-address results include the house number, street, city and state where supplied. Choose a specific suggestion before routing; OpenRF does not silently accept a guessed first match.
- Added a read-only local Valhalla status check on Plan a trip and an optional guided WSL/Docker helper under `tools/setup-valhalla-wsl.sh`. Valhalla itself and Northern California road data are **not** bundled, and setup has **not** been run for you. See [Local Valhalla setup](docs/LOCAL_VALHALLA_WSL.md).
- Public Photon remains an opt-in, best-effort demonstration service, not guaranteed U.S. street-address coverage. No automatic lookups or tracking.
- Existing reports, maps, sensor and investigation data are preserved. No database migration is required.

## v0.2.26 — Address lookup and navigation entry cleanup

- The map starts in the **legible Liberty style** again; dark map remains optional under Map settings.
- The destination input uses the full available width. A single **Start navigation** button with a diagonal paper-plane icon replaces the old Route button. It currently initiates route **planning**; turn-by-turn guidance is not implemented.
- **Online address suggestions** are optional, off by default, and use public Photon only after the operator opts in. Typed addresses are sent to the address provider over HTTPS; the browser's coordinates are **not** sent to the geocoder. The public Photon demo is fair-use limited and might be unavailable. Self-hosted Photon or explicitly configured MapTiler remain supported.
- A one-shot browser location request supplies a fresh starting point when the previous fix is stale, with visible errors if permissions are denied.
- With Valhalla and a regional road graph running locally, OpenRF can draw the returned road geometry and show planned maneuvers. Without it, **only a labeled dashed straight-line reference** is drawn—not a drivable route.
- Future options such as avoid highways, known ALPR cameras, road incidents and police reports are **planned, not implemented**. See [v0.2.26 installation and tests](docs/releases/000-099/RELEASE_0.2.26_TESTS.md).

## v0.2.25 — Valhalla road-route adapter and address suggestions

- Added a local Valhalla interface, advanced multi-stop planning, geocoding support when configured, and the experimental dark map style. These capabilities remain present; v0.2.26 restores the Liberty default and adds optional public address suggestions.
- Detailed setup instructions are retained at [v0.2.25 tests](docs/releases/000-099/RELEASE_0.2.25_TESTS.md).

## v0.2.24 — Map-first navigation and Rural Route research

- **Map is the primary workspace:** compact destination entry appears directly above the map, with an optional expandable **Plan a trip** workspace beneath it. There is no separate primary Navigation page. Stored destinations or `latitude, longitude` may be entered in the quick bar, with suggestions from private saved locations.
- The starting point defaults to your latest browser-reported location (when available and no custom origin has been entered). The map never starts background GPS tracking or saves navigation fixes. A custom origin is available in the expanded planner. Denied, stale, or unsupported location fixes fail clearly rather than guessing.
- **No address geocoding or road routing yet:** arbitrary street addresses are *not* resolved; an explicit message explains the limitation. Previews are still labeled **direct line, not a drivable route**. Full multi-stop navigation, roads and directions depend on the later routing engine and road graph.
- **Recenter button:** compact location crosshair below the map’s zoom and compass controls. A recent browser fix recenters immediately; otherwise it requests a new permitted fix without background tracking or saving.
- **Clean map opening:** optional offline basemap and map-file controls now sit below the main map and GPS survey waypoints. The small Survey Map layout opens without those panels pushing the map down the screen. Map controls remain available under **Map settings** and Layers. Required map attribution remains accessible.
- **Observation form:** Use my location now sits after the accuracy field, keeping coordinate and accuracy controls together. Existing secure location provenance remains unchanged.
- **Routing architecture:** reviewed the prior Rural Route history (MapLibre, previous HERE/Google Directions and later TomTom integration). Plan a local Linux-native Valhalla adapter using OSM-derived regional road graphs, with origin/destination and maneuver data normalized through OpenRF's JSON API; no live routing engine was bundled or configured in v0.2.24. See [routing design notes](docs/ROUTING_ENGINE_DECISION.md) and [release checks](docs/releases/000-099/RELEASE_0.2.24_TESTS.md).
- No schema migration, new Python dependencies, traffic API keys, third-party location requests, RF hardware data, or changes to the local sensor system.

## v0.2.23 — Navigation foundation and compact map UI

- **Navigation (new page):** manually enter a starting coordinate and a destination; request a fresh browser location only by clicking the button; or choose the destination by tapping the Survey Map. No automatic location tracking or GPS recording.
- **Local saved destinations:** up to 250 named coordinates retained in a new additive `navigation_destinations` SQLite table, independent from observations, waypoint tracks, signal evidence and investigation records. Save, reuse or remove them through the navigation interface.
- **Geographic preview:** a dashed straight-line overlay connects the selected positions; the app shows great-circle distance in miles/kilometers and initial bearing. **This is NOT road routing, driving distance, turn-by-turn directions, police identification, or camera-aware route planning.** Do not use the line for driving instructions. Real routing, voice guidance, source-verified ALPR alerts, and radar integration remain future milestones.
- **Map cleanup:** removed the redundant full-width **Add observation manually** button under Map. Retained the + map action and map-click observation placement, now with smaller 32px borderless stacked-layers and + controls. **Map copyright attribution remains accessible** through a more discreet credit disclosure (can't remove required credits).
- Moved **Use my location** to immediately beneath the longitude field in the observation form. Existing browser-provenance and accuracy logic are unchanged. No third-party routing service, paid account, or new Python dependency.
- New API: `GET/POST /api/navigation/destinations` and `DELETE /api/navigation/destinations/{id}`, loopback-only with existing origin protection; input ranges and fields are validated. See [v0.2.23 test guide](docs/releases/000-099/RELEASE_0.2.23_TESTS.md).

## v0.2.22 — Observation location shortcut and reliable startup

- **Bug fix:** The initial browser refresh requested a hardware-readiness result but failed to assign the returned value. Fixed the client-side `Readiness is not defined` error; the banner no longer incorrectly identifies all refresh errors as a local-server disconnection. The Hardware readiness checklist remains read-only.
- **Use my location:** Open Map → + (or Saved → Add observation) and press **Use my location** beneath the latitude/longitude fields. The browser requests a fresh location only at that moment and fills the coordinates and reported accuracy. Nothing is saved until you press **Save locally**. When geolocation is denied or unavailable, use manual coordinates or tap a map point.
- Location data is labeled **BROWSER_REPORTED**, and optional fix age is recorded using existing storage columns. Desktop/VPN location may be inaccurate; a browser position is an **observer location**, not proof of a camera, transmitter or police vehicle location. Manually edited coordinates are not mislabeled as GPS. Stale fixes must be refreshed before saving.
- No new Python dependencies, background location tracking, RF capabilities or database migration. See [v0.2.22 test guide](docs/releases/000-099/RELEASE_0.2.22_TESTS.md).

## v0.2.21 — Hardware readiness and map actions

- **Hardware → Readiness checklist** evaluates the actual Linux inventory and previously requested Wi-Fi/USB activity, without initiating a scan, serial read, or device probe. It differentiates visible/accessible USB ports, permission failures, missing wireless interfaces, recent protocol replies, stale replies, and disconnected devices. All detected capabilities are **unverified until explicitly tested**. BLE, SDR, external GNSS and police radar remain **not implemented**.
- **Refresh hardware** now refreshes diagnostics and the readiness checklist as well as the inventory. **Export readiness JSON** downloads only the conservative status/checklist and aggregate counts, excluding private serial IDs, Wi-Fi addresses, raw readings and GPS records. It is not proof that a receiver is working.
- The Survey Map's **Layers** control is smaller, uses a familiar stacked-layers SVG, and remains at lower right. The adjacent **+** control opens the existing manual observation form **without silently assigning GPS or map-center coordinates**. Tap the map at a specific location to prefill coordinates instead.
- Added spacing below **Add observation manually** to separate it from the optional GPS waypoint card on narrow screens. No changes to stored observations, waypoints, captures, maps or the offline SQLite schema. No hardware driver dependency added. See [v0.2.21 tests](docs/releases/000-099/RELEASE_0.2.21_TESTS.md).

## v0.2.20 — Manual, session-linked browser GPS waypoints

Go to **Map → GPS-linked survey waypoints** and start an investigation on **Sessions** first. Select the investigation, optionally enter a waypoint note, and click **Save a fresh location waypoint**. The browser asks for current geolocation only upon each explicit click. No background tracking, path reconstruction or RF acquisition occurs. A successfully saved waypoint is linked to that investigation and retains browser accuracy, fix timestamp and age, plus the server's receipt time. No satellite fix or external GNSS hardware is claimed.

**Show saved waypoints on map** is OFF by default, and only affects the selected investigation. Point markers work with the online vector map or offline coordinate/raster fallback. Separate points do not imply a driven route or transmitter location. **Export session GeoJSON** confirms before downloading precise location records; consider privacy before sharing the downloaded file. You can delete a single waypoint with confirmation without deleting investigation observations or scan captures. Waypoint export requires local API access and does not upload anything to third parties.

The additive `survey_waypoints` SQLite table is initialized automatically without overwriting existing data. The previous investigation HTML/JSON report does not yet include waypoints. See [v0.2.20 test guide](docs/releases/000-099/RELEASE_0.2.20_TESTS.md).

## v0.2.19 — Advanced historical signal analysis

- In **Analysis → Signal history**, choose a compatible saved measurement series by identifier, kind, measurement unit, evidence source, receiver label, reported hardware identity, and recorded frequency. Unlike the previous identifier-only chart, different devices, units or frequencies never share an axis or a line. Both the graph and comparison panel now use the same grouping rules.
- Inspect **all / last 24 hours / last 7 days / last 30 days** of *saved* readings, relative to the newest reading in that series. A time-scaled chart displays values plus a median guideline; a summary lists count/median/min/max and timestamp span. A collapsible recent-readings list shows time basis and investigation assignment.
- Charts render a maximum of ~202 sample points using a min/max sampling algorithm, preserving spikes and dips in the plotted sample. All matching rows are still included in descriptive statistics and export. No chart reveals distance or source location, and saved measurements are never live scans.
- **Export selected series CSV** downloads only selected saved readings, with reported unit, provenance and receiver/time identity. **Precise observer GPS fields are omitted by default**; use the opt-in checkbox if necessary. Synthetic DEMO data is excluded unless independently enabled in the history panel. No remote requests are made for analysis/export and no database changes are needed.
- Browser/history comparisons are still limited to the latest 10,000 observations loaded by the local API; some older measurements could therefore be absent from the view. Unverified hardware, cached Wi-Fi readings and old/estimated timestamps retain caution labels. See [v0.2.20 tests](docs/releases/000-099/RELEASE_0.2.20_TESTS.md).

## v0.2.18 — Printable investigation reports

- On **Sessions → Investigation report**, choose a saved investigation (or use its **Report** button). Preview a self-contained, print-friendly HTML report in a new tab, use the browser Print menu to **Save as PDF**, or download standalone **HTML** and **JSON** copies. The report is generated on demand from local SQLite records rather than potentially truncated browser lists.
- Each report includes session start/end/status, historical observations with evidence provenance and notes, explicitly saved one-shot survey captures including zero-result scans, source/category counts, and median/range summaries of compatible signal readings. The summaries only group identical kind, evidence source, identifier, receiver label, hardware ID, MHz and measurement unit; dBm is not compared with NetworkManager quality %.
- **Privacy by default:** synthetic DEMO observations and precise survey latitude/longitude are excluded unless their respective checkboxes are enabled. Coordinates describe **observer** survey positions, never RF source positions. Notes and identifiers can still contain personal information and should be reviewed before sharing.
- Reports are explicitly **HISTORICAL / NOT LIVE**. Source device identity, measurement accuracy, timestamps, calibration and scan freshness may be unverified. Empty investigations produce truthful empty reports. Large reports are capped at 5,000 observation records, 1,000 captures, and 150 metric groups, with visible truncation notices and original matching record counts.
- New read-only endpoints: `/api/reports/sessions/<id>.html` and `/api/reports/sessions/<id>.json`. HTML is self-contained without external assets; no report records are saved back to SQLite. No new libraries, auto uploads, live hardware scan, routing, radar reception or database migration. See [v0.2.18 tests](docs/releases/000-099/RELEASE_0.2.18_TESTS.md).

## v0.2.17 — Historical signal comparisons

- On **Analysis → Compare saved signal history**, inspect historical measurements grouped by category, identifier, metric/unit, source, receiver label, reported hardware ID and recorded frequency. This prevents accidental comparisons of RSSI dBm against NetworkManager quality %, or results from different receivers/observations with the same identifier.
- **Earlier half vs later half** compares time-ordered saved readings. **Two investigation sessions** instead compares two explicitly selected sessions when both contain comparable samples. The panel shows medians, ranges, sample counts, timestamp spans, median difference and limitations.
- **Export comparison CSV** downloads the original baseline and follow-up records with measurement units, device/source provenance, GPS observer coordinates (if present), session IDs and timestamp basis. It is generated locally and does not modify the database. Spreadsheet-style formula injection is escaped.
- DEMO data is excluded unless enabled via **Include SYNTHETIC DEMO / HISTORICAL readings**; manual readings retain their unverified status. The browser's saved-record endpoint is limited to the latest 10,000 observations, and incomplete or unmatched groups cannot produce a comparison.
- No new RF hardware capability, live RF classification, location estimate, network transfer, database migration, third-party dependency, routing or radar detection. See [v0.2.17 testing](docs/releases/000-099/RELEASE_0.2.17_TESTS.md).

## v0.2.16 — Saved Observations Explorer

- On **Saved / Discoveries**, filter existing local observations by text, type, evidence source, investigation session, recorded age (past day/week/month), or presence of survey coordinates. Sort by observation timestamp in either direction; use **Clear filters** without reloading the app.
- **Investigations → Records** now opens Saved with a visible, editable investigation filter instead of a hidden session-only mode that required a browser refresh to clear.
- **Export shown CSV** downloads only matching saved observations using the browser; it includes original `source`, `source_device`, timestamps, measurement units, survey coordinates/accuracy, session/capture references and hardware provenance where available. It does not change the existing full-export endpoints or upload anything. Spreadsheet-style formula strings in user text are escaped.
- DEMO data remains opt-in; imported, manually entered and sensor-reported records are not reclassified as live. Time-window filters use the browser clock and `observed_at` timestamps, not device-sensor clock inference. Stored record lists are currently capped to the latest 10,000 rows by the existing backend, and the explorer reports this limit.
- No database migrations, new Python dependencies, collection in the background, or change to radar/navigation feature status. Existing map UX and optional offline files are preserved. See [v0.2.16 testing](docs/releases/000-099/RELEASE_0.2.16_TESTS.md).

## v0.2.15 — Fuller U.S. overview and smooth GPS camera

- Opening the Survey Map still starts on a U.S. overview when there is no previously chosen map view. After browser location permission is accepted and a fix is obtained, MapLibre smoothly pans and zooms to the browser-reported position with a bounded flight instead of snapping instantly.
- A fix delivered *before* the online map style finishes loading is kept pending and animated after the style becomes ready. A manual map gesture made during the location request prevents an unsolicited automatic recenter; the My browser location button may always be used explicitly.
- The local coordinate-grid / offline raster fallback now also moves and zooms gradually, with interruption on drag/wheel/zoom buttons. Motion-reduction preferences avoid animation.
- Offline-area tools remain available but optional, labeled as offline tile management and collapsed by default. No change to map downloads, USB/ESP32 receivers, investigations or SQLite storage. See [v0.2.15 test guide](docs/releases/000-099/RELEASE_0.2.15_TESTS.md).

## v0.2.12 — Licensed raster tile ZIP → offline MBTiles

- **Survey Map → Manage offline map areas**: export a saved area as a **provider-neutral XYZ tile plan JSON** with geographic bounds and per-zoom x/y ranges. This is an acquisition *plan*, not map data, a download, an API endpoint for a provider, or a coverage guarantee.
- **Import local tile ZIP to MBTiles**: choose a ZIP containing tiles in `z/x/y.png` / `.jpg` / `.webp` paths (optionally inside `tiles/` or one root folder). Select an existing saved area, enter a new map name, original provider/source name and required attribution, pick the archive's XYZ or TMS row numbering, and confirm actual offline/archive rights. OpenRF validates and clips the ZIP to your area, converts selected tiles to standard TMS MBTiles, and installs it into private local storage. It cannot fetch or generate source map tiles; **provider permission is required**. Never use bulk raster requests to public OpenStreetMap tile servers for this.
- **Safety:** no overwriting existing packages; no extraction to filesystem paths; rejects traversal, symlinks, malicious path layouts, corrupt images, duplicates and mixed image formats; bounded 512 MiB input/output and 10,000 selected tiles. Source ZIP stays on the user's computer and is not changed. No migration to user investigation SQLite, new dependency, automatic upload, live RF scan, or radar implementation.
- See [Tile ZIP workflow](docs/TILE_ZIP_IMPORT.md), [Offline Maps](docs/OFFLINE_MAPS.md) and [release tests](docs/releases/000-099/RELEASE_0.2.12_TESTS.md).

## v0.2.11 — Geographic area planner and local MBTiles subset builder

- **Survey Map → Manage offline map areas → Plan a geographic area**: choose two opposite corners directly on the map (online vector or offline raster grid), capture the visible map extent, or enter west/south/east/north coordinates manually. Plan zooms 0–18 and save named areas locally outside Git, separate from observations. During two-corner selection, map clicks do not add observations. Saved plans can be viewed, exported as GeoJSON or deleted without removing maps or investigations.
- **Create local MBTiles subset**: select a previously installed and licensed *raster* MBTiles map and a saved area. With explicit confirmation that the source license permits derivatives, create a new package containing **only existing local tiles** intersecting that area/zoom range. Includes source attribution; no automatic download, no remote tile requests, no overwritten source, no promise of complete geographic coverage. Bound to 10,000 candidate tiles and 512 MiB tile payload per subset; existing 1 GiB browser import limit unchanged. A plan works even without source tiles, but a basemap requires a source package.
- See [Offline Maps](docs/OFFLINE_MAPS.md) for privacy, Web Mercator, license, zoom/extent limitations. All existing v0.2.10 features and Android archive are preserved. No SQLite investigation database changes, extra Python packages, new ESP32 driver, radar detection, or external RF scanning.

## v0.2.10 — Offline map area manager

- **Survey Map → Manage offline map areas** can now import raster MBTiles from the browser, inspect the declared map boundaries, zoom range, size and provider attribution, center on the selected region, and explicitly remove that local map package. Streams up to 1 GiB to a private staging file without loading the entire archive into RAM. Rejects unsupported/corrupted files and duplicate names; no existing local map or observation database is overwritten. See [Offline Maps](docs/OFFLINE_MAPS.md).
- **No automatic tile-area downloads:** Public OpenStreetMap tile servers remain off-limits for offline prefetching; only previously licensed local MBTiles packages may be imported. Vector basemap remains online. Offline grid and observation pins work without internet.
- Hardware and sensor inventory now explicitly list the radar receiver module as **NOT IMPLEMENTED**, rather than silently implying generic RF hardware can detect it. Added a [long-range receive-only police radar module roadmap](docs/RADAR_RECEIVER_ROADMAP.md) for future X/K/Ka and LIDAR detection. **No radar hardware, radar detection, range, or laser sensor is implemented in this release.**
- Preserved previous map behavior, SQLite data, USB diagnostics, one-shot Wi-Fi, investigations, archived Android project, and ESP32 firmware. No schema migration or required new Python packages.

## v0.2.9 — Local raster basemaps, offline grid and optional cached MapLibre

- **Raster fallback no longer calls OpenStreetMap's public tile servers**, which reject some restricted requests and prohibit offline-area prefetching. If no local basemap is selected, the existing draggable Web Mercator grid, geolocation dot and recorded survey pins remain interactive without a network.
- Copy a licensed prebuilt **raster MBTiles** file (PNG/JPEG/WebP) to `~/.local/share/openrf/maps/` on Linux/WSL. Select it in the Survey Map **Offline basemap** dropdown and use **Refresh maps**. Tiles are read read-only from this separate local folder, with no request to an external server. No map downloads or tile uploads are implemented. See [Offline Mapping](docs/OFFLINE_MAPS.md).
- Optional one-time `python3 tools/cache-maplibre.py` copies MapLibre v5.24.0 JavaScript and CSS from the pinned upstream release to `~/.local/share/openrf/assets/`. When not cached, the server redirects those resources to the existing CDN for online vector-map mode; the grid/MBTiles renderer works independently of MapLibre. **OpenFreeMap vector tiles remain online**, even if JS/CSS assets are cached.
- Local map packages remain outside Git and the release ZIP, and are never published by the updater. No existing observation database schema changes, recording logic changes, or hardware firmware changes.

## v0.2.8 — Experimental ESP32-S3 USB sensor firmware

Includes source-only Arduino-ESP32 3.x firmware under `firmware/esp32-s3-openrf-serial-v1/` for an ESP32-S3 device **you flash separately**. A manually requested OpenRF Serial v1 snapshot runs a passive 2.4 GHz Wi-Fi AP scan and returns up to 32 observed AP identifiers, frequency MHz, and ESP32-reported RSSI dBm. The firmware offers WIFI only; it does not claim BLE, 5/6 GHz, SDR or GPS. No board, compiler toolchain or USB port was available here; firmware flashing and live measurements are **not physically verified**. See its README for build/USB instructions and limits.

Hardware inventory now displays Linux serial port access/group hints and error messaging for firmware errors, disconnections and permission failures. Port presence or a successful handshake remains **unverified**, never proof of an authentic or calibrated sensor. No background scans or external uploads. The SQLite schema is unchanged.

## v0.2.7 — USB serial interface and sensor snapshots

A new **External USB sensor** section on Hardware allows explicit probing of an inventoried Linux `/dev/ttyUSB*` or `/dev/ttyACM*` endpoint. It will only communicate with firmware implementing `openrf.serial.v1` (see `docs/USB_SERIAL_PROTOCOL.md`). A successful probe verifies only protocol response, not hardware identity or RF correctness. **Capture one snapshot** asks a compatible module for one bounded set of measurements and saves it with unverified device provenance. Experimental ESP32-S3 firmware is included in v0.2.8, but is not flashed automatically or physically tested. Missing WSL USB passthrough is an expected unsupported state. No background scanning occurs.

Previous saved Wi-Fi snapshot features remain described below.

## v0.2.6 — Saved surveys, measurement quality and readiness

- **Save scan snapshot:** After requesting a real one-shot Linux Wi-Fi scan, choose **Save scan snapshot** on the Survey Map or Analysis screen. This saves the verified server-returned results **as one atomic capture**, including a zero-result retrieval. Individual AP saves from v0.2.5 still work. Scanning is never automatic or continuous.
- **Optional survey coordinates:** Check **Attach observer position from scan time** before saving. The browser must already have returned a location fix **within 60 seconds before scan request**. If none was recent, save without coordinates or use **My location** and initiate a new scan. A coordinate is *where the browser reported the receiver*, never the AP/transmitter location, and is not independently verified as GNSS.
- **Capture history:** Investigations now list saved Wi-Fi snapshots and show how many observations were attached to each session. Snapshots include source adapter, UTC retrieval time, freshness warnings, quality units, observer coordinate origin, optional fix age, and returned/saved counts. No-result scans are listed as events, never as detected signals.
- **Signal analysis:** The chart can show repeated measured NetworkManager signal-quality percentages separately from manually entered **RSSI dBm**. These quantities are never merged or interpreted as distance. Cached AP results may still occur. CSV/GeoJSON include capture IDs, percent quality, and location provenance.
- **Diagnostics:** Hardware now shows a read-only readiness/last-retrieval report. Visible interfaces are not evidence of an attached working SDR/BLE/GNSS sensor.
- **Database migration:** Automatic additive SQLite schema upgrade preserves prior observations and sessions. Back up the private database if it contains valuable records. The release was tested on SQLite fixtures but not yet on your WSL data.

On the WSL machine with only `eth0`, **Save scan snapshot remains disabled until a real Linux-visible Wi-Fi interface returns an actual scan**. There are no fabricated test readings; the optional existing DEMO set remains separately marked.

## v0.2.5 — Touchscreen map controls and sensor connections

- On browser windows ≤900 CSS pixels wide, OpenRF opens directly to Survey Map, with a top-right hamburger-triggered vertical drawer from the right (Overview, Map, Analysis, Saved, Sessions, Hardware). 5-inch Raspberry Pi Touch Display 2 portrait 720×1280 and landscape 1280×720 orientations were tested in an emulated browser; no physical touchscreen or Pi OS test has occurred. Desktop layout remains unchanged. All pages remain reachable; technical signal analysis still has its own page.
- Tap the **layers icon in the bottom-right corner** on Survey Map to open a touchscreen-friendly panel. Toggle Wi-Fi, BLE, RF, cellular, infrastructure, and manual **saved survey observations**, view how many geotagged points are displayed, or request the same optional native Linux Wi-Fi one-shot scan that remains on the Analysis page. Demo records remain hidden by default.
- Markers are color-coded by recorded category. **Every marker represents where an observation was recorded, not an estimated transmitter location.** Manually entered categories remain explicitly `MANUAL` provenance. The live one-shot NetworkManager AP list has **no device coordinates**, so it remains a temporary list by default. A specific result may now be saved explicitly using a server-issued scan receipt. The user may optionally attach the browser's observer coordinates (not the AP's location).
- Browser location behavior (permission once, accuracy notice, marker, street-level zoom), vector/raster map fallback, observations, investigations, exports, database, and existing Linux hardware detection are preserved. There is no continuous BLE/Wi-Fi/SDR scan or live RF heatmap in this update.
- To preview the 5-inch layout before purchasing hardware, narrow Firefox to ≤900 CSS pixels wide or use responsive design mode. Map controls are inside the map sheet at handheld sizes.

**v0.2.5 controls:** On compact displays, the menu now sits in the top-right and the map Layers & Scan button is icon-only in the bottom-right. Browser location is applied after the map style becomes ready, preventing the zoom being lost at startup. Attribution has been reduced to a small `ⓘ` disclosure on the map with the required data credits.

**Sensor receipts:** The Hardware screen now lists adapter driver states, and NetworkManager scan results have individual **Save** buttons. Each save references an actual recently returned scan and preserves `SENSOR` provenance and retrieval timestamp. A scan may include cached entries, Wi-Fi quality percentage is not RSSI in dBm, and the user's browser location is optional and is not the access point's location. See [docs/SENSOR_CONNECTIONS.md](docs/SENSOR_CONNECTIONS.md). BLE/SDR/GNSS capture remains future work.

No special map API key is needed for the existing OpenFreeMap styles. Do not paste private keys into project source or public GitHub commits.

Hardware planning: see **[docs/HARDWARE_SHOPPING_LIST.md](docs/HARDWARE_SHOPPING_LIST.md)** for a staged parts list, estimated costs, and what not to buy yet.

## Working features

- **Dashboard:** Real counts from locally stored records and explicit environment status. No invented scan results.
- **Map:** Automatically requests browser geolocation on first visit (requires explicit permission), adds separate location marker and accuracy-aware street-level zoom; never saves browser position. MapLibre 5 with OpenFreeMap street/dark vector maps when the resources load, or an independent built-in raster map if they do not. The fallback shows a fully offline coordinate grid and can render a separately supplied raster MBTiles package; it no longer requests OpenStreetMap raster tile servers. Map clicks create manual observations at the survey coordinate.
- **Discoveries:** Save/delete manually entered signal or infrastructure observations, with coordinates, source label, timestamps, optional RSSI/frequency/identifier, and provenance. Coordinates always refer to survey location.
- **Investigations:** User-started local sessions; manually entered observations and explicitly saved Wi-Fi snapshots can be linked to an active session. Start/stop/review history; a prior ACTIVE session is marked INTERRUPTED after a process restart. No background capture or travel tracking.
- **Native Linux Wi-Fi survey:** On-demand `nmcli` access-point list if a Linux Wi-Fi interface is visible. No background scans; NetworkManager may use active probe frames and may return cached entries. SSID/BSSID, channel, frequency, security, and signal **quality %** are shown temporarily. Results are not GPS positions or RSSI dBm. Individual access points or an entire short-lived verified scan may be explicitly saved, with a UTC retrieval timestamp, source, and freshness caveat. Only captured one-shot snapshots preserve the separate quality-percent measurement column and group ID. See `docs/NATIVE_WIFI_DRIVER.md`. WSL with no Linux radio returns a clear unavailable error.
- **Signal analysis:** Inspect saved BLE/Wi-Fi/RF/cellular-labeled observations and plot either RSSI dBm or NetworkManager quality-percent history by recorded identifier (never mix units). Manually entered RSSI values remain labeled `MANUAL`; they are not a true measurement from a connected device.
- **Hardware:** Read-only visibility of real Linux USB descriptors, USB serial ports, network and Bluetooth interfaces, plus unconnected/planned sensor integrations (SDR, BLE, Wi-Fi, GNSS, CC1101 and external cellular modem). No driver availability is falsely inferred from an interface name.
- **Exports:** Local CSV and GeoJSON with source and observer-location semantics, including capture grouping and Wi-Fi quality-percent metadata. CSV escapes spreadsheet-formula injection. Nothing is uploaded automatically.
- **Optional demo data:** A user-triggered synthetic sample set marked DEMO everywhere, hidden from map/discoveries by default; remove via Dashboard.

## Test the app before buying hardware

1. Visit Overview; confirm all counts initially zero on a fresh WSL install.
2. Visit Survey Map. Online OpenFreeMap vector tiles provide street detail; if unavailable, use the built-in grid or select an installed local raster MBTiles package. Click a point or use **Add observation manually**; save a labeled note. Confirm map marker and Discoveries list. On first opening Map, the browser asks for location permission (if not previously granted/denied); with a usable fix it centers automatically. If location is blocked, unavailable, or coarse on desktop/VPN, you can still pan or use “My browser location”.
3. Start an Investigation; create another observation and confirm it appears in the session's Records view. Stop the session. Refresh the page and verify persistence.
4. Download CSV and GeoJSON; verify the saved note and the explicit `coordinate_meaning` field. Check the private database exists under `~/.local/share/openrf/openrf.sqlite3` on Linux. It is **not** inside the Git repository.
5. Check Hardware for `WSL 2 / Linux` and explicit unavailable/not-connected states. Do not expect Linux WSL to capture built-in Wi-Fi or Bluetooth devices.
6. Optional: Load synthetic demo data and check Signal History graph. Confirm demo is labeled and hidden by default on the map. Clear the demo before field use.
7. Shut down Ctrl+C and rerun; verify saved records survive. Active sessions should be marked INTERRUPTED, not silently resumed.

## Testing and privacy limits

- Backend uses Python standard library + SQLite only. GitHub Actions tests Python 3.11 and 3.14 and checks JavaScript syntax. It does **not** build an APK.
- The server binds only to 127.0.0.1 and validates request Host/Origin. It is not an authenticated multi-user server or a safe public internet service. Do not expose its port to untrusted networks.
- OpenFreeMap street vector tiles require internet. The built-in coordinate grid and any operator-installed licensed raster MBTiles package work without internet or third-party JavaScript. MapLibre JS/CSS may be cached separately. OpenRF does not itself download map areas. Data storage and API do not need network access.
- Continuous/background Wi-Fi capture, raw frame monitoring, BLE, SDR, cellular modem integration, hardware GPS, RF heatmaps, advanced localization, road navigation, and a Raspberry Pi kiosk installer are future work; no unverified detection or hardware capability is claimed.
- Current sessions store manually entered observations, not automatically collected scan cycles. Data is not migrated from the Android Room database automatically; the prior Android app and its local phone database are left untouched.
- The old Android workflow is retired on deployment, but the old source is preserved. To continue Android development later, use that archived source, not the Linux application bundle.

## Local developer tests

```bash
cd /mnt/c/projects/OpenRF
python3 -m unittest discover -s tests -v
python3 -m compileall -q openrf
node tests/test_frontend.js
```

Detailed architecture: `docs/ARCHITECTURE.md`. License selection is pending; do not publish the repository as reusable open-source code until an actual license is selected and all dependency terms have been reviewed.

## v0.2.1 layout/map fixes retained

- The old map was using the wrong kind of MapLibre 6 script. This release references a compatible classic MapLibre 5 distribution.
- If browser extensions, VPN, or network policies block MapLibre, the raster fallback appears automatically; use **Offline / raster**/**Try online vector** to switch manually. Raster mode uses only a coordinate grid or locally installed MBTiles tiles; it never contacts OSM public raster tile servers.
- Opening Survey Map automatically requests browser location once; the button can retry manually. Neither stores GPS coordinates. WSL cannot supply actual GPS fixes without appropriate hardware.
- All page headers now top-align; the scanner's records panel has 20px separation from the two panels above it.
- Open **Hardware → Detected host devices** to inspect USB descriptors and Linux-visible interfaces. These read-only entries do not prove that a radio device is supported or operational. `Refresh inventory` doesn't run a wireless scan.
- Stop/restart the OpenRF Python server after installing new source; press `Ctrl+C` in Ubuntu and rerun `python3 -m openrf`. Refresh your Windows browser with `Ctrl+F5` to discard previous scripts.

## v0.2.5 validation walkthrough

1. Resize Firefox to ~720 px wide. OpenRF should open Map by default and show a hamburger in the top-left corner. Open it to see all six destinations in a vertical drawer; tap outside it or press Escape to dismiss. Confirm the page has no sideways scrolling. Map layers open from **Layers & Scan**. Desktop still opens Overview.
2. In the sheet, toggle Wi-Fi/BLE/etc. Existing geotagged saved observations should appear/disappear on both vector and raster maps without being deleted. Other records and DEMO controls remain separate.
3. Tap **Scan Linux Wi-Fi once** in the map panel. WSL with only `eth0` must report unavailable; this is not a Wi-Fi discovery failure and must never create map pins. On supported native Linux, NetworkManager results appear temporarily, not geolocated.
4. Use the sheet’s **My location** control. It should preserve the permission behavior that worked in v0.2.2; no coordinates are stored. Check switching map styles and vector/raster mode.
5. Test the Analysis, Saved, Sessions, Hardware and Overview pages. Ensure existing database records, exports and user-started investigations are still available.

## Historical v0.2.2 validation walkthrough

1. Survey Map should request browser geolocation once upon first opening. If allowed, it recenters (zoom 15 with a reasonably accurate fix). A blue location marker is **not** an observation or an RF transmitter. On Windows/VPN a browser fix might be approximate. No coordinates are saved or transmitted to the OpenRF backend by this step.
2. Toggle Raster fallback / Try vector map; center and zoom should persist. Both modes support the geolocation marker and manual observations.
3. Scanner → Scan Wi-Fi once: on your current WSL machine with only `eth0`, expect “No Linux Wi-Fi interface is visible”; do not expect fabricated nearby networks. If a native Linux Wi-Fi adapter + NetworkManager is available, it returns a temporary access-point list. This is a manually invoked scan, possibly active probing, not continuous capture.
4. Hardware → Confirm Wi-Fi readiness message matches the Linux interface inventory.
5. Check observations, investigations and exports from v0.2.1 survive; no database migration. Use `python3 -m unittest discover -s tests -v` and `node tests/test_frontend.js`.

The one-shot driver was tested with mocked NetworkManager responses, **not physical RF hardware**, and the site behavior was checked with a fixture browser location, **not an actual Windows location fix**.

## v0.2.28 — robust full-street address lookup

- Route submission of a complete U.S. street address (e.g. `100 Main St, Jackson, CA`) can use the U.S. Census Bureau one-line geocoder after **explicit online lookup opt-in**. It returns a street-range approximation, not a verified entrance. Confirm the pin on the map before relying on it.
- Live typing suggestions still use Photon/MapTiler; public Photon is a demonstration endpoint and may reject or time out. Census is **not** a live autocomplete service, and city-only searches need Photon, saved places or the map picker.
- Choose destination on map is now directly beside destination entry and works without internet address lookup.
- On submit, inspect and select the returned address; do not silently route to a fuzzy or interpolated result.
- Real road routes still depend on local Valhalla. If it is not reachable, lines are labeled direct references and **never** imply turn-by-turn navigation.


## v0.2.30 — configure reliable U.S. address autocomplete

Public Photon is a **demo service**, not a guaranteed address autocomplete backend. For more dependable U.S. suggestions, OpenRF now accepts an optional **MapTiler Geocoding API key** from its map UI:

1. Create or use a MapTiler account/API key at https://cloud.maptiler.com/ (plan usage and key restrictions apply). A map tile URL or unrelated OpenMap/OpenFreeMap key is **not** a MapTiler geocoding API key.
2. On the Survey Map, expand **Address search setup** and paste the key into **MapTiler API key**. Click **Save key locally**. Do not post or commit the key. It is stored at `~/.config/openrf/geocoding.json` in Ubuntu with owner-only file permissions; it is outside the source ZIP, updater-managed paths, and Git. You can remove it using the UI.
3. Check **Online U.S. address search**, then open the panel and click **Test suggestions**. This tests a fixed sample city name; it sends no GPS. If the test reports HTTP 403, check the key, its permitted geocoding service and key restrictions. If DNS/TLS/proxy errors appear, check Ubuntu connectivity.
4. Type part of a U.S. address and **select the intended suggestion**. Press **Start navigation**. Unresolved address text is never silently routed to the first fuzzy result. If local Valhalla is ready and has road coverage, the result follows actual roads. If Valhalla is unavailable, only an explicitly labeled straight line appears.

The online opt-in is **off on each fresh page load**, including when a private provider is configured. Local Photon remains supported if separately installed. Without a key, public Photon may be throttled or unavailable; complete U.S. street addresses can still use the opt-in Census lookup when its service responds. Neither option guarantees street-by-street autocomplete. No address-search request automatically includes browser GPS, and no navigation request stores travel history. No geocoding service is bundled or required for manual survey features.

Local Valhalla health (separate from address search): `bash tools/setup-valhalla-wsl.sh --status`. You can always choose the destination directly on the map to test routing without geocoding. This release does **not** implement continuous driving navigation, GPS-following or audible turn instructions.

The Map destination picker also uses **tap once to select** with a crosshair cursor and a temporary yellow destination marker; it is not a draggable GPS pin. Press Escape or choose the picker again to cancel. No observation is recorded.


## v0.2.56 — optional national ALPR download + larger offline road ROUTING regions

The existing **Map → Layers** overlay has an optional **Download / update nationwide ALPRs** button. After a successful explicit download, community-mapped camera points are indexed and cached in a local private SQLite snapshot; the browser requests only the currently visible area. A local GeoJSON(.gz) import fallback is also available. Manual camera records are preserved across national refresh failures. No positions are verified solely because they appear in an OSM/community feed. No live data feed was downloaded or verified in this release.

**Optional offline Valhalla road routing**, not additional visible map tiles, now supports four profiles: existing Northern California, all California, western US (including Nevada), and the whole United States. The expanded graph source files and output are separate from managed project code, stored under `~/.local/share/openrf/valhalla/`; downloads require explicit commands, adequate storage/RAM and a working Docker daemon. Full-US routing is **not** a lightweight bundle: the raw extract is roughly 11.4 GB and the processing/output needs considerably more space. The release ZIP includes none of it.

Read [Offline Valhalla routing region setup](docs/VALHALLA_ROUTING_REGIONS.md) and start with `bash tools/setup-valhalla-wsl.sh --plan --region west` from Ubuntu. To install California instead, run `bash tools/setup-valhalla-wsl.sh --install --region california`. This **does not** configure online geocoding, prebuilt map visuals or camera avoidance. The existing v0.2.52 right-side map layout, offline Amador/Calaveras basemap and radio tools are unchanged.

### Public cellular reference (v0.2.228)

See [Cellular reference layers and offline imports](docs/CELLULAR_REFERENCE.md) for tower downloads, estimated cell data, FCC carrier coverage and source limitations.

<!-- Architecture branch history (separate version sequence) -->

## OpenRF v0.2.280 — Phase 0E workspace and event separation

- Convert the ten previously extracted classic workspace scripts to native ES modules, preserving the declaration bodies. Keep the map-location timer private, expose the existing receiver registry through the transitional compatibility entry point, and move nine event-registration groups out of the central app while preserving their original invocation order. No new features, runtime dependencies or UI redesign. Phase 0E remains active: navigation-specific event wiring and real-browser validation are still outstanding. See [frontend migration notes](docs/FRONTEND_MIGRATION.md).

## OpenRF v0.2.279 — Phase 0E native navigation workspace modules

- Extract 114 navigation and offline-area function declarations into nine native ES modules. Load them through a versioned, declaration-only module entry point before the classic application. Preserve function bodies, global compatibility, startup/event registration order, HTML page fragments, local API and existing consent behavior. Extend explicit HTTP asset allowlist and CI syntax checks to `.mjs`. Phase 0E remains in progress: remaining classic workspaces and event wiring still need safe boundaries; 0F has not started. See [frontend migration notes](docs/FRONTEND_MIGRATION.md).

## OpenRF v0.2.278 — Phase 0E workspace and HTML modularization

- Extract nine declaration-only workspace scripts and split the offline HTML source into 20 page fragments plus two shell fragments. Generated static HTML remains available offline and is verified against its sources. Preserve startup order, existing interface and native Kiwix code. Phase 0E remains underway; no work on 0F. See [frontend migration notes](docs/FRONTEND_MIGRATION.md).

## OpenRF v0.2.277 — Phase 0D shared frontend utilities

- Route all explicit first-party frontend fetch calls through the shared transport, preserve raw response and consent options, consolidate 21 additional JSON adapters and remaining duplicate HTML escaping tables. No new dependencies, workspace extraction, or intentional visual changes. See [frontend migration notes](docs/FRONTEND_MIGRATION.md).

## OpenRF v0.2.276 — Phase 0C domain extraction

All domain API paths now use the centralized registry; the remaining Survival Library HTTP handlers and USB weather ownership guard have dedicated modules. Existing functionality and native Kiwix implementation are preserved. See [Phase 0 roadmap](docs/PHASE_0_ROADMAP.md) and [route migration](docs/ROUTE_MIGRATION.md).

## OpenRF v0.2.275 — Phase 0D / 0E frontend foundations

Introduce shared escaping, formatting and JSON transport helpers; separate the hardware workspace functions from the main app. No new dependencies or intentional UI changes. See [frontend migration notes](docs/FRONTEND_MIGRATION.md).

## OpenRF v0.2.274 — Phase 0B / 0C remaining backend domains

Extract 67 additional method/path registrations, including binary uploads, map tiles and reports, navigation and messaging. Survival Library and Kiwix handlers remain unchanged pending troubleshooting. See [route migration notes](docs/ROUTE_MIGRATION.md).

## OpenRF v0.2.273 — Phase 0B / 0C parameterized routing

Add full-match route patterns, explicit early POST dispatch and centralized DELETE dispatch; extract surveillance, hardware and deletion routes. The private API remains loopback-only. See [route migration notes](docs/ROUTE_MIGRATION.md).

## OpenRF v0.2.272 — Phase 0B / 0C multi-domain routing

Move another 136 exact API routes into domain modules, preserving API behavior and private loopback boundaries. See [Phase 0](docs/PHASE_0_ROADMAP.md) and [route migration notes](docs/ROUTE_MIGRATION.md). Dynamic and special requests remain in the original dispatcher.

## OpenRF v0.2.271 — Phase 0B / 0C routing foundation

Centralize exact API route matching and JSON limits; migrate the first 25 weather and device/health endpoints into domain modules. See [Phase 0](docs/PHASE_0_ROADMAP.md) and [route migration notes](docs/ROUTE_MIGRATION.md). Existing UI and API contracts are retained; expansion remains paused.

## OpenRF v0.2.270 — Phase 0A stability baseline

Fix the camera diagnostic response race and add concurrency regression tests. The feature expansion roadmap is temporarily paused for [Phase 0 — Architecture, Security & Stability](docs/PHASE_0_ROADMAP.md). No feature removals or new hardware requirements.

## OpenRF v0.2.269 — Field Toolkit foundation

Open Field Toolkit from the sidebar. Four offline tabs cover radio, power, navigation and outdoor calculations. No Kiwix or hardware dependency. See [Field Toolkit](docs/FIELD_TOOLKIT.md) and [Expansion roadmap](docs/EXPANSION_ROADMAP.md).


<!-- Shared earlier history -->
