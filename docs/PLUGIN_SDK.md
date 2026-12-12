# Experimental expansion SDK (15L)

The SDK is an offline, source-level developer interface for reviewing expansion descriptors and exercising a bounded synthetic driver. It extends the existing [hardware expansion inventory](HARDWARE_EXPANSION.md); all 14 existing adapters remain under their original owners, access checks and lifecycles. This is not a third-party executable plugin installer or sandbox.

## Version 1 descriptor

Pass UTF-8 JSON bytes (1–4096 bytes) to `openrf.drivers.sdk.parse_manifest`. Exactly four fields are required; unknown or duplicate fields, unsupported versions, invalid IDs and unrecognized or duplicate capabilities are rejected.

```json
{"sdk_version":1,"driver_id":"openrf.synthetic_counter","title":"Synthetic counter (DEMO)","capabilities":["synthetic_read"]}
```

IDs use two lower-case identifier components separated by a dot (each 1–32 characters). Titles are printable, trimmed strings of 1–80 characters. Allowed capability declarations are `synthetic_read`, `device_read`, `device_receive`, and `device_control`. A valid declaration is metadata only, not an entitlement; no import paths, entrypoints, commands, device paths, network destinations or credentials are accepted. An unknown valid driver is `not_allowlisted`; the exact built-in fixture is `synthetic_opt_in_required`. Only reviewed source code can expand the executable allowlist. Never import untrusted Python packages as a result of parsing a manifest.

## Local developer rehearsal

From a trusted checkout in Linux/WSL, run the following Python example using the built-in fixture. It generates counters, **not measurements**. No data is stored or transmitted.

```python
from openrf.drivers.sdk import FIXTURE_MANIFEST, SyntheticSession

# Explicit developer confirmation for this one synthetic session.
with SyntheticSession(FIXTURE_MANIFEST, confirmed=True) as driver:
    sample = driver.read()
    print(sample.provenance, sample.sequence, sample.value, sample.unit)
# DEMO 1 1 count
assert driver.state == 'closed'
```

Lifecycle: construction is disabled and requires exact `confirmed=True`; `start()` activates once; `read()` requires active state and returns immutable demo samples with driver ID, increasing sequence, integer count, `DEMO` provenance and `hardware_verified=False`. At most 16 samples per session; the next read closes the session and raises an error. `close()` is idempotent; closed sessions cannot restart. Context-manager exit closes even on an exception. The fixture is synchronous, intended for a single caller, with no background work or hardware. It must never feed live observation, mapping, weather or alert pipelines.

Run `python3 -m unittest discover -s tests -p 'test_driver_sdk_v125.py' -v` to exercise the contract. The existing authenticated hardware-manager route includes SDK metadata and the Hardware connection overview displays availability, not runtime execution. No new route, guest access, UI run button, discovery, downloads, persistence or dependency.

## Future adapter review gate

Review source and dependencies, protocol and license, identity and units, timestamp/freshness semantics, explicit authorization, resource limits, timeout/cancellation and cleanup, failures and calibration. Actual hardware actions must remain in the owning authenticated module; a descriptor alone cannot grant permission. A future external plugin runtime needs its own security design, process isolation, version negotiation, install trust, permission enforcement, revocation, and native acceptance. This SDK is not a Python security boundary against code already running inside the process. Physical device validation and independent review remain pending.
