# Changelog archive — part 01

60 original entries (v0.2.269–v0.2.319). Original order retained, including repeated version headings from merged branches. [Current changelog](../../CHANGELOG.md).

## OpenRF v0.2.319 — Phase 0I final optional-service audit

- Validate all optional service attribute claims before assigning them; reject collisions with previously registered or existing server attributes. Seal registration after startup and check that the disable allowlist refers to registered services. Test each of the 27 startup-disable IDs against real server construction, exact transitive dependency states and cleanup. Preserve all 34 service records, core service construction, default-enabled behavior, data and API contracts. No runtime switches, new dependencies, schema or login changes. See [optional feature architecture](../PHASE_0I_OPTIONAL_FEATURES.md).

## OpenRF v0.2.318 — Phase 0I optional mesh transports

- Register Meshtastic, MeshCore and Reticulum as independent startup-configurable services. Dedicated unavailable routes return authenticated 503; aggregate dashboards distinguish unavailable services from disconnected hardware. Retain local drafts, saved queues, public directories and USB ownership arbitration. An unavailable emergency transport cannot claim a queued send or fabricate delivery. Inbox scans identify omitted transports. No runtime switching or schema changes.

## OpenRF v0.2.317 — Phase 0I optional surveillance and download services

- Register six surveillance service records with a common startup-disable root and five independent map/camera job managers. Preserve map viewing, manual camera records, device enumeration and installed data. Unavailable service routes return authenticated 503; combined nationwide update requires both managers. No runtime toggling or schema changes. Mesh transport optionalization deferred pending emergency and serial ownership audit.

## OpenRF v0.2.316 — Phase 0I optional receiver and Bluetooth modules

- Register eight additional startup-configurable services: SDR capture, RTL-433 weather receiver, radio receiver, channel scanning, APRS, external audio, live audio and Bluetooth file transfer. Channel scanning depends on the radio receiver. Disabled or unavailable services return authenticated 503 responses. Keep receiver arbitration and consent gates, existing files and default startup behavior.
- Add an on-demand, read-only App Settings module status panel. Initialization is not hardware readiness. No runtime switching, schema, authentication or new dependencies. See [optional feature architecture](../PHASE_0I_OPTIONAL_FEATURES.md).

## OpenRF v0.2.315 — Phase 0I optional reference services

- Register the three public mesh directories, cellular reference catalog and coverage transfer manager as optional startup services; preserve default initialization and saved files. Defer their direct imports into factories, return authenticated 503 responses when unavailable, and block coverage transfer initialization if the catalog is disabled or unavailable.
- Coverage transfer disable leaves installed coverage and read-only inventory available. Document remaining mandatory and unregistered service groups. No runtime toggling, schema, UI or authentication changes. See [optional feature architecture](../PHASE_0I_OPTIONAL_FEATURES.md).

## OpenRF v0.2.314 — Phase 0I optional service registry

- Introduce startup-only optional feature registry with seven service records, explicit dependency checks, isolated expected initialization failures, and authenticated `/api/device/features` diagnostics.
- Add opt-in `OPENRF_DISABLED_FEATURES` allowlist for five components; defaults unchanged, existing files preserved, disabled/dependent endpoints return unavailable. No runtime plugin loading, new dependencies, schema or login changes. See [optional feature architecture](../PHASE_0I_OPTIONAL_FEATURES.md).

## OpenRF v0.2.313 — Phase 0H surveillance and library worker ownership

- Guard motion clip termination by recording ID, serialize timer and frame-worker cleanup, retain owned timers and FFmpeg children until cleanup succeeds, and retain schedule ownership when stop/finalization fails. Keep disarm and deletion retryable; report STOPPING without restarting a failed disarm.
- Make library migration and optional Kolibri import shutdown report unfinished workers/children; recover failed thread launches and reject new work after shutdown. No schema, runtime dependency or authentication changes. See [resource audit](../PHASE_0H_RESOURCE_AUDIT.md) and [validation](../releases/300-319/RELEASE_0.2.313_TESTS.md).

## OpenRF v0.2.312 — Phase 0H messaging and transfer shutdown

- Retain mesh serial sessions and Reticulum workers on incomplete cleanup, reserve their ports, reject replacement sessions until cleanup completes, and make stop/disconnect retryable. Preserve asynchronous MeshCore shutdown ownership. Defer mesh service shutdown while the monitor remains active.
- Clean up failed Bluetooth worker launches, cancel accepted connections and await transfer threads. Display stopping states in messaging controls. No schema, dependency or authentication changes. See [resource audit](../PHASE_0H_RESOURCE_AUDIT.md) and [validation](../releases/300-319/RELEASE_0.2.312_TESTS.md).

## OpenRF v0.2.311 — Phase 0H receiver shutdown ownership

- Track radio, USB audio, live audio, RTL-SDR and RTL-433 workers and owned subprocesses. Close returns incomplete when a child or worker cannot be confirmed stopped; keep ownership for explicit cleanup retry. Release child pipes only after exit and completion of the pipe reader. Handle worker startup failures without silently dropping a running child.
- Report shutdown completion for channel scan and APRS workers and recover failed worker launches. Defer the shared radio receiver shutdown while the channel scan producer remains active. Preserve the recovery lock on incomplete cleanup.
- Six focused regression tests cover synthetic subprocesses, launch failure, timeout, retry and server dependency ordering. No schema, login or dependency changes. See [resource audit](../PHASE_0H_RESOURCE_AUDIT.md).

## OpenRF v0.2.310 — Phase 0H guest and recording shutdown

- Close guest request admission, interrupt connected sockets and drain requests before closing the guest reader. Retain incomplete sessions for retry, recover partial guest-server launch failures, and block storage changes or replacement sessions while cleanup remains incomplete.
- Retain recording processes and USB relay ownership until termination and database finalization succeed; reject recording starts after close. Defer recorder cleanup if schedules or live motion report incomplete shutdown. Return live motion thread completion from close.
- Retain Kiwix subprocess ownership on failed termination, hide the reader address and propagate monitor completion through guest cleanup. Native Kiwix authentication remains deferred.
- Seven new regression tests and a guest status UI test cover retryable cleanup. No schema, login or dependency changes. See [resource audit](../PHASE_0H_RESOURCE_AUDIT.md).

## OpenRF v0.2.309 — Phase 0H HTTP request drain and preview shutdown

- Serialize request admission with shutdown; count admitted handlers before thread launch and release slots after request socket cleanup, including failure paths. Stop accepting requests, close the listener and wait up to four seconds for admitted HTTP work before closing service dependencies.
- Retain the database recovery lock and defer service cleanup on incomplete HTTP drain; an explicit subsequent close can retry. Cancel long-lived surveillance preview transports on shutdown, interrupt silent FFmpeg pipe waits and detach shared USB preview subscribers without stopping recording prematurely. Release preview slots on failed response headers.
- Six new regression tests cover actual HTTP and child-process shutdown, recovery-lock retention, late admission rejection, failure paths and preview cleanup. No schema, authentication, UI or dependency changes. See [resource audit](../PHASE_0H_RESOURCE_AUDIT.md).

## OpenRF v0.2.308 — Phase 0H weather, mesh and recovery lock lifecycle

- Reject weather recording starts after close, recover from failed worker construction and final-state updates, bound the thread join, and redact unexpected sample diagnostics.
- Bound mesh monitor joins, reject collection after stop, and copy nested status data. Report actual join completion from library downloads, coverage transfers and surveillance scheduling.
- Retain the recovery lock when a service reports incomplete cleanup or raises an exception. Close the listener and continue other cleanup; retry only unsuccessful close actions on a subsequent explicit close. Keep incomplete shutdowns alive until retry or process exit. No schema, UI or authentication changes. See [resource audit](../PHASE_0H_RESOURCE_AUDIT.md).

## OpenRF v0.2.307 — Phase 0H regional worker and server cleanup

- Cooperatively cancel regional camera imports on shutdown, stop provider retries, check cancellation inside the write transaction, reject new work after close, and display a cancelled outcome. Retain existing camera data.
- Close initialized managers on partial server startup failure. Isolate service cleanup failures, release the acquired recovery lock and socket, and avoid logging arbitrary unexpected exception details. Preserve existing service dependency order. No schema or login changes. See [resource audit](../PHASE_0H_RESOURCE_AUDIT.md).

## OpenRF v0.2.306 — Phase 0H download worker lifecycle

- Recover failed topo/trip and nationwide camera worker launches; retain thread ownership and reject new work after shutdown. Add bounded shutdown waits and report workers still active.
- Check cancellation before map publication and inside national camera transactions; preserve atomic publication and prior data. Add seven regression tests. No schema, authentication or UI changes. See [resource audit](../PHASE_0H_RESOURCE_AUDIT.md).

## OpenRF v0.2.305 — Phase 0H resource ownership and worker recovery

- Close SQLite fixture connections explicitly in eleven test modules, retaining transaction semantics; protect mesh-history connection setup on error.
- Recover regional camera-import state after thread launch failure; isolate nested status snapshots under the existing lock. Add three regression tests.
- Preserve schemas, user data, security policies and existing functionality. 0H remains underway; cancellation and shutdown review and deferred 0G gates remain open.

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

## OpenRF v0.2.300 — Phase 0G credential lifecycle and guest boundary

- Anchor credential publication and cleanup to a checked owner-only directory descriptor; use exclusive owner-only temporary files and atomic replacement. Cleanup refuses symlinks, nonregular files, insecure files and different credentials. Remove the current credential before closing the administrative listener, including startup failure after publication.
- Reject duplicate Host, Origin, Fetch Metadata, Authorization and Range headers in the separate read-only guest service; reject same-site cross-origin fetches and add same-origin resource policy. Keep direct QR/address access, selected-file downloads, text browsing, guest ZIM browsing, HTTPS and explicit sharing opt-in.
- Preserve normal Basic/Bearer login and existing map/browser permissions. Native reader isolation and real browser/Electron verification remain open; no Phase 0H changes.

## OpenRF v0.2.299 — Phase 0G response and embedded-content isolation

- Centralize private HTTP response security headers for buffered responses and surveillance/document streams. Keep the existing application shell policy, restrict document framing on script responses, and use inert policies for data and generated reports (inline report CSS only). Add same-origin resource protection throughout the private listener.
- Refuse embedded administrative shell requests carrying frame/object Fetch Metadata, even with valid credentials. Reject Kiwix reader URLs on the administrative port and invalid reader ports while preserving existing native-reader session navigation and sandbox compatibility.
- Preserve Basic/Bearer login behavior, loopback binding, guest-sharing service, map permissions and existing data formats. Native Kiwix and actual browser/Electron validation remain outstanding. Phase 0G continues.

## OpenRF v0.2.298 — Python 3.11 CI compatibility hotfix

- Fix the nested f-string quotation in the Survival Library checksum-mismatch regression without changing the fixture data or application logic. Compile the Python test and tool sources before running CI tests.
- No new Phase 0G changes; resume security hardening after the hotfix. Existing native Kiwix and hardware validation remain open.

## OpenRF v0.2.297 — Phase 0G local authentication foundation

- Default-enable per-launch random Basic/Bearer credentials at the central HTTP boundary before private API dispatch, including early upload routes. Keep the loopback-only health status/version and public static assets available. Publish a private Linux/WSL credential file and integrate the optional Electron launcher with exact local origin/realm checks.
- Tighten Host, Origin, Fetch Metadata and CSP rules. Keep Kiwix and the existing guest-sharing server unchanged. No remote administrative listener or new portal. Preserve current browser/frame and inline-style functionality pending verified CSP separation.
- **New browser login:** username `openrf`; run `cat ~/.local/share/openrf/runtime/admin-8765.token` in a second WSL/Linux terminal for the current launch password (replace 8765 for a custom port). See [security notes](../PHASE_0G_SECURITY.md). Do not share the password or save it in Git. Browser/Electron startup and native reader testing remain open; 0G is not complete.

## OpenRF v0.2.296 — Phase 0F shared state ownership

- Continue only Phase 0F from reconciled v0.2.295. Move all eight identified cross-workspace bindings and 14 initial defaults into the existing state factory (118 fields total), keeping original preference reads and event registration order. Keep GPS fixes, cache entries and timer handles in memory only.
- Preserve the seven affected workspace/event module bodies except for state qualification. Preserve prior event names, shared object identity and feature-private state. Add native-module checks for dialog cancellation, stale GPS callbacks, topo polling and address cache/provider ownership.
- No new persistence, visual changes, runtime dependencies or 0G work. Browser startup/lifecycle, native Kiwix and physical hardware testing remain outstanding.

## OpenRF v0.2.295 — Phase 0F browser preference boundary

- Continue only Phase 0F from reconciled v0.2.294. Consolidate all 30 first-party browser storage operations in 11 consuming scripts through a shared, explicit local/session storage API and central reload detection. Retain existing keys, values, scope, validation, and feature-specific fallback policies; no new storage or network operations.
- Preserve tab/scroll restoration, map settings, navigation preferences, browser bookmarks, cellular coverage selections and unread counters. Add tests for storage scope isolation, absent/blocked storage, quota errors, reload semantics and the centralized boundary. Record state and event ownership in docs/PHASE_0F_STATE_OWNERSHIP.md.
- Remaining cross-workspace mutable state and event ownership migration stays in 0F; native browser testing, Kiwix troubleshooting and physical hardware verification remain outstanding. No visual changes or 0G work.

## v0.2.294 — Phase 0F shared state and page lifecycle foundation

- Start only Phase 0F from reconciled v0.2.293. Centralize the initial shared application state factory in frontend-core.js; retain the existing mutable state identity, subsequent preference initialization and feature-private state. No new persistence or automatic network/hardware actions.
- Centralize page lifecycle event planning and synchronous native document dispatch, preserving names, order, repeated selections, hide notifications and map initialization order. Keep existing feature listeners unchanged. No runtime dependencies or markup changes beyond cache/version keys.
- Add regression coverage for exact baseline state defaults, independent collections, all 20 page event sequences, repeat selections and real showPage navigation consent/order. Additional shared state ownership and cross-feature event audit remain within 0F. Browser validation for 0E is still open.

## v0.2.293 — Phase 0E frontend dependency and startup contract

- Continue only 0E from reconciled v0.2.292. Convert nine scoped, inert helper scripts to native browser module loading, preserving their source, existing namespaces, parser order and CommonJS test compatibility.
- Replace implicit publication of every workspace export with an explicit 304-name contract across 22 imported modules. Preflight the complete contract for export drift, collisions and availability before publishing bindings. No state redesign or new runtime dependencies.
- Record the ordered 76-script HTML entry list and 22 imported workspace dependencies. Regression checks exercise all 98 served script URLs, MIME types and Host rejection, compare the nine helpers in classic and module contexts, and verify that a late collision or unexpected export cannot partially publish the bridge.
- Remaining classic feature scripts are already privately scoped (IIFEs), apart from the shared app shell; retain these intentionally until an explicit dependency/state migration is safe. The map vendor script remains unchanged. App state/event lifecycle work belongs to 0F, and feature initialization/lifecycle changes belong to 0I. Native browser startup and layout are not validated; Chromium navigation was blocked by environment policy. 0E is not marked fully complete.

## v0.2.292 — Phase 0E application shell and capture separation

- Continue Phase 0E from reconciled v0.2.291 only; no 0F state redesign.
- Move 32 functions (application shell, map controls, manual observation UI, scan capture) into two native modules, and 18 additional event/startup groups into the event-binding module. Preserve original bodies and invocation positions; central app.js is 579 lines.
- Retain shared state, preferences, and classic compatibility globals until a separately validated migration. The native entry exports 304 bindings. Preserve existing APIs, consent, map data, and the Survival Library and Field Toolkit implementations.
- Add regression checks for all 50 extracted source bodies and the real native scan-capture module's confirmation, scan-time observer fix and single-use receipt behavior. Real browser navigation is still blocked by the test environment; 0E remains open.

## v0.2.291 — Phase 0E navigation and startup separation

- Continue Phase 0E from the reconciled v0.2.290 source, without starting 0F.
- Extract 40 offline-map, navigation and application-startup groups (861 original lines) into explicit native module functions. Preserve source bodies, original invocation order, and cross-module lexical bindings.
- Retain the consent and privacy guards, hardware interfaces and existing page markup. All Survival Library, Kiwix, AI, Kolibri and Field Toolkit source logic is unchanged.
- New tests verify the original source hashes, actual module registration, explicit GPS and recording gates, and startup success/fallback. Browser and physical validation remain outstanding.

## v0.2.290 — Reconciliation candidate

Merge the v0.2.289 Survival Library branch and the separate v0.2.280 architecture branch. Overlapping historical version numbers refer to separate branches. Phase 0E remains underway; no live Kiwix, hardware or browser validation is implied. See docs/BRANCH_RECONCILIATION.md.

## v0.2.289 — Kiwix mirror recovery

- Continue past DNS, HTTP and unsuitable response errors on official endpoints; remove obsolete lbo host from fallback attempts.
- Use exact HTTPS archive URLs from publisher Metalink metadata after direct endpoints fail, with pinned SHA-256 and size checks, public DNS check, and strict redirect restrictions. Preserve existing partials and show attempted endpoint errors.
- No live archive download verified.

## v0.2.288 — Archive size validation and Kolibri port support

- Try alternate official Kiwix endpoints if archive length, encoding, MIME type or range headers disagree. Reconcile stale catalog sizes only against exact-filename Metalink metadata with matching SHA-256; retain partials, require explicit Resume for increases over 1 MiB, recheck free space and verify the complete file before publication.
- Respect the explicit `KOLIBRI_HTTP_PORT` environment variable in local education checks and launch link; port identity remains unverified. Add the Kolibri virtual environment to PATH when starting OpenRF.

## v0.2.287 — English reference catalog and download reliability

- Display English-containing Kiwix entries only, including old cached metadata; remove language dropdown. Local files and old download jobs are retained.
- Align survival pack checkboxes in four responsive columns, simplify catalog filters, and use compact teal progress bars.
- On HTTP 404/410, retry publisher checksum requests on official Kiwix endpoints and use strictly validated Metalink SHA-256 metadata if needed. Retry archive requests on official endpoints; report metadata versus archive failures. Preserve exact archive edition, strict range resume, mandatory SHA-256 verification, and no-overwrite publication. Non-official redirects remain refused.

## v0.2.286 — Survival Library navigation and approval polish

- Keep local AI approval checked for the current open page, not persisted across reloads. Every question still requires explicit submission; model download/removal confirmations remain separate.
- Switching Survival Library subtabs or using Back to library navigation scrolls to the library card, below the sticky Emergency tabs, instead of the page top.
- Place storage configuration shortcuts inside the indexed-library and archive-download cards, not as standalone rows above them.
- Save completed local AI answers manually, or opt in to automatic saving in Settings. Search, reopen and delete saved snapshots (question, model, answer and original excerpts) without inference. Private SQLite storage; off by default, maximum 500 entries; not shared or exported.

## v0.2.285 — Survival Library navigation delivery fix

- Register the Survival Library tab controller in the local HTTP static allowlist.
- Add a real HTTP regression test for every script and stylesheet referenced by the main UI. No model or archive download is automatic.

## v0.2.284 — Survival Library organization and AI feedback

- Four local subviews: AI Assistant, Library, Downloads and Settings. Keep all original controls and data, move storage/model setup out of daily reading, and reveal reader on citation navigation.
- Consistent card, field, checkbox and button spacing; visible accordion chevrons and pointer cursors.
- Replace native AI ask/model-download confirmation with explicit inline approval. Show missing model/question/approval feedback and local request state. Live Ollama testing remains pending.

## v0.2.283 — Clean source bundle and Survival Library corrections

- Build with the official source-only release builder; exclude Python bytecode and cache files. Correct indexed-library card markup and preserve prior release notes. Auto-select a sole installed AI model and provide a missing-question message.

## v0.2.282 — Survival Library AI layout and spacing pass

- Reorganize Emergency → Survival Library so the Offline reference assistant is visible near the top instead of hidden inside an accordion.
- Move the Built-in Survival Handbook lower on the page and collapse it by default so it no longer blocks quicker access to library tools.
- Wrap the indexed-file search area in its own card and add consistent spacing between library cards, labels, button rows and pager controls.
- Make the AI answer area permanently visible with clearer idle, working, success and failure states, and auto-scroll results into view after local search or model requests.

## v0.2.281 — Survival Library hands-on UI refinements

- Space handbook accordions and adjacent library panels. Put storage actions on a separate wrapping row under the full-width folder input.
- Keep all six Emergency tabs on one row, with horizontal scrolling on narrow screens and an opaque sticky backing. Preserve tab state and scroll behavior.
- Refresh library introduction and local path example. No backend feature changes.

## v0.2.280 — Survival Library Enhancement 8 (Phase 17)

- Separate optional Kolibri education panel with CLI/home readiness, unverified loopback port check, home filesystem free space, installed channel inventory through `listchannels`, and native service/online discovery links.
- Discover trusted `KOLIBRI_DATA/content/databases` exports by channel ID; explicitly confirmed background disk import executes `importchannel` then `importcontent` with stage status and source identity checks. No shell, sudo, automatic online import, account changes, delete or reordering commands. One bridge operation at a time; normal shutdown terminates its active child. No persistent job/resume or per-resource verification.
- Native Kolibri UI retains online discovery, content sizes, selection, course/user administration and updates. The CLI installation must use the same OS account and `KOLIBRI_HOME` as the service; home free space may differ from content storage. Actual Kolibri installation and ARM64 testing pending.
- Add education backend/frontend tests and local/CI JavaScript preflight checks. Correct README release references.

## v0.2.279 — Survival Library Enhancement 7 (Phase 16)

- Add opt-in local Ollama model manager: curated Qwen2.5 0.5B, 1.5B and 7B presets, estimated registry sizes and conservative total-RAM planning guidance; list locally installed models and their on-disk sizes.
- Explicitly confirmed background model pull via fixed loopback API, per-blob progress, inventory verification and explicit removal of a locally installed model. One model/reference operation at a time. No automatic downloads, arbitrary remote URLs, shell commands or cloud-model presets.
- Ollama manages model files, registry access and any partial download reuse. Model-store location/free space cannot be verified by OpenRF. No pause/cancel or persistent OpenRF job across restart; refresh inventory and retry explicitly. No real registry, inference or Pi performance verification.

## v0.2.278 — Survival Library Enhancement 6 (Phase 15)

- Add explicit preview and one persistent background copy job for selected files or all present indexed resources (up to 10,000), with destination identity, storage capacity, conflict and stale selection checks. Copy only; no source removal or destination overwrite.
- Pause/resume after restart; compare partial prefix to source, compute SHA-256 during copying and reread destination before publication. Identical existing files are reused after hashing; same-size different content stops the job. Destination hard links and directory fsync required. Abandon retains all partials and completed files. No network transfer or automatic retry.
- Preserve titles/categories on the same device; write portable v1 manifests in batches of 40 for manual restoration on another device. No private notes/history/credentials. Manifest matching is filename/size/timestamp, not independent checksum verification on another device. Physical removable media/WSL/Pi performance unverified.

## v0.2.277 — Survival Library Enhancement 5 (Phase 14)

- Add optional TLS 1.2+ guest sharing using a fresh per-session self-signed certificate with the selected IPv4 SAN. Optional native OpenSSL; no internet, CA enrollment or persistent keys. HTTPS selected by default in the UI; legacy API requests without transport retain HTTP behavior. No silent downgrade on TLS failure.
- Display exact SHA-256 certificate fingerprint and transport warning; QR encodes the HTTPS URL without credentials. Guests must independently verify the certificate before sending credentials. Mobile browser trust and fingerprint UI vary; do not bypass warnings blindly. HTTP remains explicit and unencrypted.
- Preserve private address, password, selected-file, origin and session lifetime checks. TLS handshakes run in bounded worker threads with a timeout. Add real loopback TLS and frontend tests. No physical guest-device or Pi verification.

## v0.2.276 — Survival Library Enhancement 4 (Phase 13)

- Generate a local PNG QR code for the temporary guest library address using the vendored matrix-only python-qrcode 8.2 encoder (BSD; license retained). No external QR service, imaging dependency or additional installation.
- QR contains only the guest URL, not session username/password, selected files or private metadata. Display while sharing is active; clear on stopped/failed status and panel close; warn when a loopback address cannot be reached from a phone.
- Existing manual address and password controls remain available. HTTP remains unencrypted; QR does not join Wi-Fi or bypass authentication. Physical phone scanning, LAN and Raspberry Pi tests pending.

## v0.2.275 — Survival Library Enhancement 3 (Phase 12)

- Add authenticated guest ZIM keyword search, paginated results, text article pages and validated same-archive links on the existing temporary LAN server. No guest reader installation or full archive download required. Original file downloads remain available.
- Reuse a separate, lazy, single-archive loopback Kiwix reader per sharing session; serialize guest archive operations and return a busy response instead of spawning additional readers. Stop the guest reader with the sharing session; preserve the host reader and history.
- Regenerate inert HTML with escaped text and same-origin links only; no archive scripts, styles, images, external URLs, arbitrary proxy routes or redirects. Preserve password, private LAN, file revision and storage checks. HTTP remains unencrypted.
- Add HTTP integration tests using simulated Kiwix processes. Native Kiwix compatibility, actual phone connectivity and Raspberry Pi performance remain unverified. Text-first browsing is not the full native Kiwix UI.

## v0.2.274 — Survival Library Enhancement 2

- Add optional multi-ZIM keyword retrieval via temporary loopback-only Kiwix readers, preserving the main reader. Up to four selected files total; top three HTML hits per archive; first 64 Ki characters per article, up to six ranked excerpts overall.
- Model-independent search and AI source references with original archive/article locations, skip notices and revision checks. No external links fetched, no duplicate archive index, no automatic full-library scan.
- Tests use simulated Kiwix HTTP subprocesses; real archive compatibility and live model performance remain unverified.

## v0.2.273 — Survival Library Enhancement 1

- Add bounded PDF/EPUB text extraction and revision-keyed persistent SQLite cache (32 entries / 32 MiB payload); explicitly selected files only, clearable without removing originals. Optional native Poppler `pdftotext` on Linux; no OCR.
- Add model-independent local keyword search and page/chapter-linked excerpts; expand the optional AI assistant to the same PDF/EPUB sources. Up to four selected files, six ranked excerpts; PDF/EPUB first 100 pages/chapters and 2 MiB of extracted text. TXT/HTML retain first 512 KiB limit.
- Fix local JavaScript preflight source-list drift from v0.2.272. Add actual PDF extraction fixture, EPUB cache/persistence/stale-file tests and same-origin endpoint tests.
- No whole-ZIM AI search, OCR, full-library background index or live model/hardware verification.

## v0.2.272 — Survival Library Phase 9

- Add opt-in local Ollama model inventory, system architecture and total RAM indicators, bounded single-request inference and explicit confirmation. Only the fixed loopback API is used; no model installation or cloud API integration. Configure the daemon to disable cloud features separately.
- Retrieve up to six relevant built-in handbook or explicitly selected TXT/HTML excerpts using keyword overlap. Show original source text, document links and publisher links, and warn on missing or invalid source IDs. AI is not a verified safety reference; no PDF/ZIM/EPUB retrieval, persistent chat history or model hardware validation.
- Add optional Kolibri CLI/port readiness and default local launch link; educational channels and service administration remain in Kolibri. No course bundles or automatic setup.
- Add cumulative hands-on validation checklist for all nine phases and record remaining live-device/third-party integration limits.

## v0.2.271 — Survival Library Phase 8

- Add explicit file selection (up to 40), separate temporary read-only guest listener on one private IPv4 address, strong session password, optional local address discovery, duration and stop controls. Sharing is off by default and never restarts automatically.
- Guest page lists only selected basenames, supports inert text/HTML previews and original-file downloads with single-range requests, and cannot route to the main OpenRF API. Reject stale revisions, changed files, symlink traversal, foreign Host and cross-site requests. Stop on storage change, session expiry or normal shutdown.
- Export selected portable metadata (relative filenames, sizes, timestamps, titles, categories; not notes), and explicitly restore labels for matching indexed files without overwriting existing labels or content. Actual files must be copied separately.
- HTTP is not encrypted; use only a trusted private LAN or existing hotspot. No hotspot setup changes, QR generation, remote Kiwix article browsing, automatic file migration or cryptographic manifest verification. Phone/WSL/firewall and hardware testing pending.

## v0.2.270 — Survival Library Phase 7

- Add eight curated English Kiwix collections, compact/illustrated preferences, catalog-resolved editions and size estimates, explicit missing-family notices, and deduplication by exact archive filename across selected packs.
- Preview and stage selected collections as persistent paused jobs. Existing local filename/size matches, destination conflicts and existing jobs are excluded; stale plans, insufficient storage and concurrent transfers are rejected. Resume jobs individually using the existing verified download worker.
- Add publisher reference links for manually downloading and importing documents. No additional content is bundled, no automatic third-party downloads, and no change to the built-in survival handbook.
- Live catalog matching, real downloads and physical testing remain unverified; conservative pending-space estimates may overcount partial downloads.

## v0.2.269 — Survival Library Phase 6

- Add local personal document imports (one file, up to 256 MiB), explicit no-overwrite installation and progress feedback; scan larger pre-copied files.
- Read UTF-8 plain text and inert HTML text; preview unencrypted EPUB chapters in spine order without loading scripts, styles, images or remote references. Open PDFs in the browser viewer with save-original fallback; stream audio/video with HTTP single-range seeking.
- Add persistent display titles, categories and notes, format/category filters and metadata search. Validate indexed file identity, reject symlink traversal and stale selections; private metadata remains outside source control.
- Browser-native PDF/codec playback, WSL external storage and Raspberry Pi operation remain unverified. EPUB text-only, 64 MiB archive/2 MiB chapter limits; browser imports require hard links. No OCR or full document text search.


<!-- Architecture branch history (separate version sequence) -->

## v0.2.280 — Phase 0E: Native workspaces and event registration

- Convert the ten previously extracted classic workspace scripts to native ES modules, preserving the declaration bodies. Keep the map-location timer private, expose the existing receiver registry through the transitional compatibility entry point, and move nine event-registration groups out of the central app while preserving their original invocation order. No new features, runtime dependencies or UI redesign. Phase 0E remains active: navigation-specific event wiring and real-browser validation are still outstanding. See [frontend migration notes](../FRONTEND_MIGRATION.md).

## v0.2.279 — Phase 0E: Native navigation workspace modules

- Extract 114 navigation and offline-area function declarations into nine native ES modules. Load them through a versioned, declaration-only module entry point before the classic application. Preserve function bodies, global compatibility, startup/event registration order, HTML page fragments, local API and existing consent behavior. Extend explicit HTTP asset allowlist and CI syntax checks to `.mjs`. Phase 0E remains in progress: remaining classic workspaces and event wiring still need safe boundaries; 0F has not started. See [frontend migration notes](../FRONTEND_MIGRATION.md).

## v0.2.278 — Phase 0E: Workspace extraction and HTML source separation

- Extract nine declaration-only workspace scripts and split the offline HTML source into 20 page fragments plus two shell fragments. Generated static HTML remains available offline and is verified against its sources. Preserve startup order, existing interface and native Kiwix code. Phase 0E remains underway; no work on 0F. See [frontend migration notes](../FRONTEND_MIGRATION.md).

## v0.2.277 — Phase 0D: Complete shared frontend utilities

- Route all explicit first-party frontend fetch calls through the shared transport, preserve raw response and consent options, consolidate 21 additional JSON adapters and remaining duplicate HTML escaping tables. No new dependencies, workspace extraction, or intentional visual changes. See [frontend migration notes](../FRONTEND_MIGRATION.md).

## v0.2.276 — Phase 0C: Complete domain endpoint extraction

- Register the final 20 Survival Library method/path pairs in `routes/library.py`; preserve the original nine branch bodies, content types, confirmation checks, response codes and storage locks.
- Replace 87 imports from `server.py` in domain route modules with imports from their owning modules. Relocate the shared USB weather ownership guard to `serial_access.py`; keep manual/recording behavior unchanged.
- Remove unused central-server imports. All 308 route registrations (250 exact, 58 patterns) reside in 17 domain modules; central server retains transport, static resources and lifecycle.
- Add four architecture/contract tests and update existing mock targets to the actual dependencies. Preserve frontend behavior and offline map data. Native Kiwix troubleshooting is not resolved by this refactor.
- Follow one-subphase-per-release development; 0D and 0E partial work retained without further refactoring.

## v0.2.275 — Phase 0D / 0E: Shared frontend core and hardware workspace

- Share HTML escaping, formatting and JSON request handling in `frontend-core.js`, retaining per-feature request/cache/error behavior and navigation geocode consent headers.
- Extract the existing hardware workspace functions into `hardware-workspace.js` without changing their bodies or invocation order.
- Serve both new scripts via the existing explicit local asset allowlist; load them using ordered classic deferred scripts. No new runtime dependencies or markup/layout redesign.
- Discover first-party JavaScript files in local preflight and CI instead of maintaining a syntax-check list. Add shared-core and HTTP asset tests.
- Preserve the unresolved Kiwix implementation and bundled offline map. Full ES-module, HTML and shared-state migrations remain future work.

## v0.2.274 — Phase 0B / 0C: Remaining backend domains

- Extract 53 existing handler branches into 11 existing domain modules (67 registrations).
- Register binary uploads with the early POST stage, preserving local-file selection, content type, length, explicit consent and locks; preserve binary/media downloads and route-specific validation.
- Retain legacy dependency seams, unknown-action statuses, JSON request limits and loopback security. Leave Survival Library/Kiwix handlers and offline map data untouched.
- Add HTTP regression tests for uploads, downloads, malformed paths and GNSS consent. Update three frontend source-location assertions.

## v0.2.273 — Phase 0B / 0C: Parameterized routes, surveillance and hardware

- Register 60 additional routes (29 exact, 31 full-match patterns), including all DELETE operations, surveillance media/commands and hardware/sensor endpoints.
- Separate early POST handlers with endpoint-specific body rules from the generic JSON dispatch stage. Preserve camera probe lock ordering and recording byte ranges.
- Apply the existing cross-site fetch-metadata rejection to DELETE requests as well.
- Preserve legacy server dependency injection seams, all Kiwix handlers, offline map data and remaining specialized upload/download paths. No UI or new runtime dependency.
- Extend router tests for precedence, stages, dynamic path matching and security; relocate two JS source assertions to hardware routes.

## v0.2.272 — Phase 0B / 0C: Multi-domain exact route extraction

- Move 136 additional GET/POST method-path pairs to 11 domain modules, bringing the registry to 161 entries. Preserve branch statements, status codes, validation, consent checks and locks; adjust relative imports only.
- Preserve the generic JSON-object requirement on migrated POST handlers with explicit route metadata; do not change the earlier weather validation ordering.
- Expand router regression checks to cover cross-site rejection across all registered routes, invalid non-object bodies and representative migrated read/write contracts. Update the hotspot frontend source-location assertion to follow its relocated route.
- Keep existing dynamic paths, special uploads/streams, DELETE, hardware dependency seams and all Kiwix behavior unchanged. No new runtime dependencies, authentication, CSP or UI changes.

