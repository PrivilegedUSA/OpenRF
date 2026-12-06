# OpenRF v0.2.347 — Phase 0P-E event modularization

Baseline: v0.2.346. No intentional application behavior changes. No changes to routes, data schemas, runtime dependencies or transport/authentication policy. The approved expansion roadmap and Android archive remain unchanged.

## Implementation

`openrf/static/event-bindings.mjs` is now an 11-line explicit re-export facade (previously 1,617 lines), retaining the public compatibility boundary. The 67 functions moved verbatim into nine feature modules:

| File | Lines | Responsibility |
|---|---:|---|
| events-shell.mjs | 72 | Workspace navigation, drawer, startup |
| events-survey.mjs | 155 | Wireless results, waypoints, survey map and scan capture |
| events-investigation.mjs | 116 | Field plan, discovery/history, sessions and observations |
| events-hardware.mjs | 19 | Hardware controls |
| events-map.mjs | 135 | Map display, settings, overlays and tool panes |
| events-offline.mjs | 260 | Offline maps, downloads, terrain and area controls |
| events-route.mjs | 226 | Route preferences, camera options, directions and avoidance |
| events-destination.mjs | 351 | Destination search, address consent, map picking and dragging |
| events-guidance.mjs | 291 | Route planning, voice, recording, live guidance and demo |

Registration functions execute at the unchanged `app.js` call sites; do not invoke them automatically at module evaluation. The existing compatibility bridge remains intact. Its 304 published names do not increase when event functions are re-exported. Modules still use existing shared classic bindings; this is a responsibility split, not a complete removal of global dependencies.

The server explicitly serves the nine new assets under the existing authentication and origin policy. The release synchronizer and ZIP verifier include the facade's versioned imports. The static resource manifest and safe rendering audit belong to 0P-F, not this release.

## Validation

- Compared the previous ZIP against the new source: all 67 named function blocks and the entire `app.js` are identical. No changed handler body or invocation sequence.
- Actual ES-module graph tests, historical source hashes, listener-order/capture checks, state ownership and scan/navigation consent checks passed. The first broader JS run exposed an old shared test source reader that assumed all event blocks were physically in the facade; adjusted it to inspect the referenced feature files. The bootstrap test now distinguishes implementation exports from their existing re-exports. Existing behavior assertions were retained.
- All 231 JavaScript suites passed on rerun. 112 JavaScript syntax checks passed. 395 Python sources compiled and passed best-effort 3.11 grammar checks. 13 targeted release/HTTP asset Python tests passed. HTTP-only browser preflight passed authentication and offline asset contracts. API inventory, generated HTML and version synchronization passed.
- Built and installed the wheel locally without downloads; verified 282 managed package files byte-for-byte and authenticated installed startup/shutdown in both service profiles, including offline assets and expected startup failures.
- Full Python regression, coverage, pinned Ruff/mypy and rendered browser validation are not claimed for this release. Fresh CI is required. Actual native Kiwix and Landlock enforcement, LAN, native installers, ARM64, physical hardware and redistribution gates remain outstanding.
