# OpenRF v0.3.82 — Phase 12H

Read-only authorized sub-GHz enrollment receipts. Base v0.3.81. Manufacturer pairing happens outside OpenRF; no RF transmission, capture, replay, or garage/gate support. New optional controller protocol is not a verified commercial driver. No native firmware or physical validation. See [hardware guide](HARDWARE_EXPANSION.md).

## Changes

New `openrf/subghz_pairing.py`, additive `subghz_enrollments` SQLite table, authenticated routes and size limit, shared USB ownership, profile edit invalidation, expansion descriptor, Remotes HTML and JS, Python/JS regression tests, documentation and generated release metadata. No new external dependencies. One local unverified receipt per profile; no duplicate controller/enrollment identity. Local forget never unpairs a device. Controller reports are not independent proof, and a profile edit during the read prevents a stale receipt from being committed.

## Manual check

Create a sub-GHz profile and refresh enrollment setup. A compatible authorized non-access controller must already report a manufacturer-enrolled device. Confirm record, inspect receipt, restart and refresh, forget locally, then verify profile edit/delete invalidation. Without compatible hardware expect error, not simulated success. Never use access-control or safety equipment.

## Validation

- 59 focused Python tests passed (enrollment persistence, malformed requests, mock serial nonce/identity, stale profile race, authenticated HTTP, IR/profile regression, expansion, router, hardware manager, frontend assets/HTML/bootstrap and version checks).
- All 286 JavaScript suites passed, including the new enrollment consent, duplicate-click and local forget test.
- 526 Python sources compiled and passed best-effort Python 3.11 grammar checks. Generated HTML, version synchronization, API inventory and release history passed.
- Installed wheel: 347 files verified byte-for-byte; authenticated loopback server startup and default/reduced CLI profiles passed.
- Full Python regression, rendered browser, pinned lint/type checks, Windows updater, GitHub CI and physical controller/pairing tests remain unverified.
