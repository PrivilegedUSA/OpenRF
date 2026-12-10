# OpenRF v0.3.81 — Phase 12G

Experimental NEC consumer infrared learning and one-shot control. Compatible bridge firmware and hardware validation pending.

## Changes and manual smoke

Base: v0.3.80. New `openrf/ir_remote.py`, additive `ir_bindings` SQLite table, hardware API routes and size limit, expansion inventory, existing Remotes JS/HTML, release documentation, generated metadata and Python/JS regressions. Existing profiles remain intact; editing/deleting an IR profile clears learned bindings. No new dependency. USB operations hold the profile transaction stable while waiting on the bounded bridge exchange, so competing local writes can be delayed; no background polling. No live device or appliance confirmation, raw import, automatic retries, vendor IR code library, protocols beyond standard NEC, bridge firmware or native GPIO driver supplied. No access-control or safety-equipment use.

Manual: create a consumer TV IR profile, refresh IR setup, choose profile/bridge/action, check consent and learn from original remote. Reconfirm to send exactly once. Verify actual appliance response separately. Forget and verify send becomes unavailable. Without a compatible bridge expect an error, never a simulated success. Check profile edit invalidation. Use only authorized equipment.

## Evidence in this environment

- 49 focused Python tests passed (new IR lifecycle and mocked transport, remote profile, expansion, router, hardware manager, version checks).
- Additional 12 Python tests passed (including three overlapping IR tests, new HTTP boundary test, frontend assets/bootstrap and static resources).
- All 284 baseline JavaScript suites passed; new IR consent/duplicate-send suite passed separately (285 total).
- 524 Python sources passed compilation/3.11 grammar checks. Generated HTML, version sync, API inventory and release history passed.
- Installed wheel check completed: 346 package files verified byte-for-byte, authenticated loopback startup and CLI default/reduced profiles passed. An earlier invocation piped to `head` was truncated and is not counted.
- Full Python regression, actual rendered-browser smoke, pinned lint/type checks, Windows updater, GitHub CI, physical bridge firmware and appliance operation remain unverified.
