# Frontend migration — Phase 0D / 0E / 0F

## v0.2.294 — Shared state and page lifecycle (0F)

Centralized the 96 initial shared fields in `OpenRFCore.createApplicationState()`; each call owns fresh mutable collections. The existing app creates exactly one instance, preserving its reference and subsequent preference setup. No serialization or global state exposure is added. Page lifecycle events use `OpenRFCore.emitPageLifecycle(document, page)`, preserving the native synchronous document-event contract and map startup order. Remaining shared variable ownership and non-page event producers are still to be audited within 0F. Actual browser validation for 0E remains open.

## v0.2.293 — Phase 0E frontend dependency and startup contract

- Continue only 0E from reconciled v0.2.292. Convert nine scoped, inert helper scripts to native browser module loading, preserving their source, existing namespaces, parser order and CommonJS test compatibility.
- Replace implicit publication of every workspace export with an explicit 304-name contract across 22 imported modules. Preflight the complete contract for export drift, collisions and availability before publishing bindings. No state redesign or new runtime dependencies.
- Record the ordered 76-script HTML entry list and 22 imported workspace dependencies. Regression checks exercise all 98 served script URLs, MIME types and Host rejection, compare the nine helpers in classic and module contexts, and verify that a late collision or unexpected export cannot partially publish the bridge.
- Remaining classic feature scripts are already privately scoped (IIFEs), apart from the shared app shell; retain these intentionally until an explicit dependency/state migration is safe. The map vendor script remains unchanged. App state/event lifecycle work belongs to 0F, and feature initialization/lifecycle changes belong to 0I. Native browser startup and layout are not validated; Chromium navigation was blocked by environment policy. 0E is not marked fully complete.

## v0.2.292 — Application shell and scan capture (0E)

- Continue Phase 0E from reconciled v0.2.291 only; no 0F state redesign.
- Move 32 functions (application shell, map controls, manual observation UI, scan capture) into two native modules, and 18 additional event/startup groups into the event-binding module. Preserve original bodies and invocation positions; central app.js is 579 lines.
- Retain shared state, preferences, and classic compatibility globals until a separately validated migration. The native entry exports 304 bindings. Preserve existing APIs, consent, map data, and the Survival Library and Field Toolkit implementations.
- Add regression checks for all 50 extracted source bodies and the real native scan-capture module's confirmation, scan-time observer fix and single-use receipt behavior. Real browser navigation is still blocked by the test environment; 0E remains open.

## v0.2.291 — Navigation event wiring and startup (0E)

- Reconciled v0.2.290 is the only baseline. Forty additional event/startup groups move 861 original lines into native modules, retaining exact source bodies and ordered invocation. The compatibility entry exposes 254 exports; 49 event/startup groups are now explicit.
- `app.js` is 1,156 lines. Existing HTML differs only in release cache/version markers. Remaining shell, map/capture wiring and shared classic state still need review; 0E remains open. Shared state redesign is reserved for 0F.
- Tests exercise explicit GPS/recording consent and startup fallback with mocked browser objects; these do not validate actual browser startup or hardware. Survival Library and Field Toolkit source logic is unchanged.

## v0.2.280 — Native workspace conversion and event registration (0E)

- Replace ten extracted `.js` workspace assets with `.mjs` modules. Original bodies match the previous release byte-for-byte before the added export boundary. Export 90 functions and the existing `FIELD_RECEIVERS` registry; the location-feedback timer is private. The original ten script tags are removed. The local versioned entry point registers 214 bindings from 20 imported modules (19 workspaces and one event module). Remaining self-contained classic feature scripts still load in their existing order.
- Move nine contiguous event-registration groups into `event-bindings.mjs`: messaging navigation, waypoints, field plans, map display, wireless results, survey map, hardware, history/discoveries, and session/observation forms. Each function is called at the original position in `app.js`. Reconstructing the moved code and original workspace marker names yields exactly the v0.2.279 central script. `app.js` is now 1,937 lines (previously 2,220).
- The compatibility entry point remains transitional: exports are available to existing classic scripts, and module functions refer to shared app state when invoked. No application-state redesign (0F) has started. Some navigation event wiring is still intertwined with startup and remains in `app.js` for further incremental separation. Actual browser startup/layout and hardware verification remain outstanding. The Kiwix implementation and offline map remain unchanged.
- Regression checks load the real ES-module graph without a DOM, verify all 214 bindings, and exercise the nine event-registration functions against controlled DOM fixtures (92 listener registrations, in baseline order with original capture flags). Tests also exercise the receiver-selection callback, preserve source-contract checks, and verify the new asset URLs and Host rejection through the loopback HTTP server. The old ten workspace `.js` files are intentionally superseded by the `.mjs` files; they are not loaded or served by the updated app. No user data or resources are removed.

## v0.2.279 — Native navigation workspace boundaries (0E)

- Move 114 original function declarations, unchanged, into nine `.mjs` files: offline area, destination search, navigation alerts, directions review, road planning, destination preview, destination map, navigation follow and navigation demo. `app.js` shrinks from 4,263 to 2,220 lines, including source-location markers. Reconstruction from actual runtime source matches v0.2.278 exactly.
- The native module entry point `navigation-workspaces.mjs` is a parser-inserted, non-async module script ordered before the deferred classic app. Its static imports are local and versioned. Module bodies are inert until called. The entry point registers the original function names for existing classic callers; shared application state and DOM bindings are read only when the functions run. Duplicate own global names fail explicitly. The compatibility boundary is transitional, not a fully isolated module graph.
- The existing static-file allowlist names all ten new assets explicitly, retains Host validation, and serves JavaScript MIME types. Node syntax checks include `.mjs`. The native-module VM test executes the actual import graph, verifies its exports and tests classic lexical binding interoperability. Existing source-contract tests reconstruct original declaration positions without weakening their behavior assertions.
- No changes to native Kiwix code, radio/device management, storage schema, UI layout, runtime dependency requirements, or offline map resources. Event handlers and state initialization remain in their original order; do not move them until their dependencies are explicit.
- Still in 0E: safely modularize remaining classic workspaces and event wiring, then validate startup in a real browser. Shared state redesign belongs to 0F, not this patch. Browser layout and actual hardware are unverified. This release does not solve the open Kiwix troubleshooting issue.

## v0.2.278 — 0E workspace extraction and HTML source separation

- Nine declaration-only workspace scripts: investigations, survey map, wireless result rendering, history, vector map controls, vector map rendering, location, waypoints and raster map. Their executable function bodies are byte-identical to v0.2.277. `app.js` retains startup and event registrations at their previous positions; the scripts are loaded before it, after the existing shared helpers. No extra startup requests or new background activity.
- The canonical HTML sources are now `tools/frontend_html/order.json`, the two shell fragments and 20 page fragments. To edit a page, edit its fragment and run `python3 tools/build_frontend_html.py` from the project root. To edit script tags, style references or release version markers, edit `shell-start.html` and regenerate; page-local version labels belong in their corresponding fragment. `python3 tools/build_frontend_html.py --check` is a read-only stale-output check. The existing static index is generated and checked in, so an offline installation needs no build step and no extra requests for HTML fragments.
- Source-oriented legacy tests that span moved declarations load the actual workspace source from its location markers, in the original source order. Separate tests check the real script tags, distinct declarations, no initialization-time DOM/network dependencies, HTTP serving and generated HTML equality. This preserves the original functional assertions; it is not a substitute for browser integration tests.
- 0E is still open. The compatibility globals and major navigation/event-wiring blocks remain in `app.js`. Do not begin 0F or declare native ES-module migration complete. Remaining work must establish safe module boundaries, retain event behavior and avoid duplicating the application state.

## v0.2.277 — 0D shared frontend utilities

- All explicit first-party `fetch` calls pass through `OpenRFCore.request`, preserving URL, options, binary responses, abort signals, and keepalive. Browser-managed image/audio/iframe/navigation downloads and MapLibre/vendor networking are not fetch calls in first-party code and remain separate audit targets for 0G. No authentication or LAN exposure changes.
- Migrate 21 additional JSON adapters to `requestJSON` with explicit legacy status-before-parse, custom fallback, optional error field, and invalid JSON behavior. Domain-specific status, schema validation, raw downloads and multi-stage workflows retain their own response handling over the shared transport. No automatic retries or consent changes.
- Centralize the last two duplicate escaping tables in camera layers and route guidance. Route guidance retains CommonJS support for offline calculation tests. Numeric/unit/time formatting that represents different domain semantics stays local.
- Version cache keys for changed assets; VM tests load the real core rather than stubbing the migrated adapters. The test guards against reintroducing direct fetch and duplicate escaping tables in first-party scripts.
- No workspace extraction or native module conversion in this patch. The native Kiwix backend is byte-identical; only the Survival Library JSON transport is shared. Live Kiwix troubleshooting is still unresolved.

## v0.2.275

`frontend-core.js` is a frozen, namespaced classic-script dependency, loaded first using `defer`. This is deliberately a compatibility step, not a completed ES-module migration. It performs no network requests on load. Its `escapeHTML` treats missing values as empty strings, whereas `escapeString` preserves previous String coercion for null and undefined. Neither helper sanitizes URLs, CSS, or script contexts. Do not use an HTML escaping helper as a universal sanitizer.

`requestJSON(url, options, profile)` forwards existing fetch options; `jsonRequest` preserves legacy GET/POST/DELETE JSON conventions, no-store options, HTTP error wording and optional invalid-JSON handling. The main app wrapper still controls explicit geocoding consent. Binary transfers, streaming, specialized radio APIs and Kiwix are left in place. No new authentication is implied. No remote endpoint is introduced. A later authentication migration must audit all transports, including any direct fetch calls.

`hardware-workspace.js` contains the existing capture, hardware, serial, readiness and inventory functions verbatim. It has no initialization side effects; functions reference app state when called. The compatibility globals remain until 0F state work. HTML structure and CSS are unchanged; scripts are allowlisted and loaded in deterministic order. Static asset query versions match the cumulative release. No frontend build step is required.

Regression tests: `node tests/test_frontend_core.js`; `python -m unittest discover -s tests -p test_frontend_assets.py -v`; `bash tools/test-openrf-linux.sh`. Existing VM tests load the core before the migrated feature script; source assertions follow relocated hardware functions. Browser rendering and physical device testing are separate validation gates. Kiwix troubleshooting remains open.

Next: migrate more JSON adapters with their exact contracts, then isolate more feature-specific code and HTML. Keep dependency order explicit; only switch to native modules once shared globals and existing startup dependencies have been accounted for.

## v0.3.2 startup compatibility

The canonical `.mjs` modules and native bridge remain available for testing. The actual shell uses a generated strict classic bridge, `navigation-runtime.js`, to remove mixed classic/module loading from the startup dependency chain. Regenerate with `python tools/build_frontend_runtime.py` after editing module sources. All explicit export and markup-sink checks still apply. Startup now reports incomplete initialization and protects an explicit page selection from delayed initial restoration.
