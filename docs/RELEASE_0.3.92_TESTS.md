# OpenRF v0.3.92 — Phase 13C

Base: v0.3.91. Last operator-reported passing GitHub run was v0.3.90.

Changed: `openrf/vehicle_diagnostics/usb.py`, package docstring, `openrf/routes/hardware.py`, `tests/test_vehicle_usb_v392.py`, router body limit and route-count assertion, versioned frontend metadata, API inventory, README, roadmap, changelog, integration plan and release index. No new dependencies, migration or UI.

See [integration plan](OPENAUTODIAG_INTEGRATION.md) for the bounded USB connection probe, adapter configuration and remaining limitations. No hardware connected or live vehicle data. HTTP cancellation, physical adapter/vehicle tests and full scan deferred. No code clearing or raw commands.

Validation results recorded below.

Completed on Python 3.13.5 / Node 22.16.0:

- 51 focused Python tests passed, including 9 new probe tests (pseudo-terminal, malformed frames, timeout, cooperative cancellation, strict request validation, API authorization, busy lock, cleanup), previous OBD parser, earlier CI contracts, release and route registry tests.
- 543 Python sources compiled and passed best-effort 3.11 grammar check; release identifiers, generated HTML, API inventory, release history (361 records, 304 archived entries, 1272 links) and JavaScript release-version test passed.
- An installed-wheel check before the final route cancellation/body-limit changes reached authenticated startup, rejected unsafe startup cases and default CLI lifecycle; timed out before finishing. Not counted as a completed final-version package check.

Full Python and JS regression, coverage, lint/type checks, rendered browser, complete final-version installed wheel check, Windows installation, GitHub CI and physical hardware are unverified. The API supports cooperative shutdown cancellation, not a user cancellation endpoint. Existing deferred hardware milestones remain unchanged.
