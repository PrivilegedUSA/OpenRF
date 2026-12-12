# OpenRF roadmap outlook — v0.3.26 (December 9, 2026)

This is a historical planning estimate with phase placement updated at v0.3.89; earlier totals and progress ranges are not current forecasts. It is not a replacement for the [master roadmap](../ROADMAP.md), [expansion roadmap](EXPANSION_ROADMAP.md), or [Phase 0 plan](PHASE_0_ROADMAP.md). The subsequently approved [Phases 16–19](FIELD_EXPANSION_ROADMAP.md) are not included in this historical estimate. Phase completion means delivered software scope, not physical or production validation.

| Workstream | Status / remaining work | Illustrative additional patches |
|---|---|---:|
| 0–4 | Foundation, toolkit, journal, network, regional map layers delivered; provider acquisition and outstanding validation remain | Included below / cross-cutting |
| 5 | 5E integrity, 5F updates, 5G readiness; acquisition expansion | 3–5 |
| 6 | Terrain profile, line of sight, Fresnel clearance, modeled propagation with assumptions | 4–6 |
| 7 | 7A–J hotspot, portal, opt-in content, bulletin board, permissions, multi-hop networking, HaLow, sync, relay | 10–16 |
| 8 | Local automation rules, schedules, alerts, event history and safety limits | 4–6 |
| 9 | Encrypted vault, backup/recovery, threat model and cryptography validation | 4–6 |
| 10 | Satellite pass predictions, supported digital radio reception and telemetry | 5–8 |
| 11 | Trusted pairing, selective sync, Pocket interoperability | 5–8 |
| 12 | Environmental, thermal, lightning, radiation and power sensors | 4–7 |
| 15 | Search, dashboard, themes, self-test, backup, storage, verified updates, plugin SDK | 7–11 |
| Garage/gate | Authorized paired controller, saved devices, local safety controls, supported hardware | 3–5 |
| 13 | OpenAutoDiag: 13A–13H initial software delivered, 13H partial; 13I–13J planned, licensing and hardware validation pending | 2 planned batches |
| 14 | RoamRF integration | TBD after source review |
| 20–21 | Comprehensive review and physical device development | TBD |
| Deferred integrations and validation | Automatic map data, existing radio and navigation gaps, native Pi/ARM64, installers, realistic data, field and power tests | 7–15 |
| **Total rough software and integration patch budget** | Overlap between workstreams; actual scope may change after hardware/source review | **60–100** |

Subjective progress ranges: core application foundation 85–95%; full intended software scope 45–55%; complete portable hardware platform 20–30%. These are not code-count or test-based measurements. No completion date promised: patch sizes, available development time, hardware delivery, licensing, physical testing and OpenAutoDiag source review determine calendar duration. Estimates exclude manufacturing lead times and certification. Physical validation must be performed on real hardware, not inferred from simulated tests.

Separate existing plans remain active: [amateur radio](AMATEUR_RADIO_ROADMAP.md), [emergency and broadcast](EMERGENCY_AND_BROADCAST_ROADMAP.md), [radar receiver](RADAR_RECEIVER_ROADMAP.md), [hardware shopping list](HARDWARE_SHOPPING_LIST.md), [native hardware validation](HAM_HARDWARE_VALIDATION.md), [offline maps](OFFLINE_MAPS.md), [regional map intelligence](MAP_INTELLIGENCE.md). The full portable build still requires power, thermal and battery validation, enclosure design, GPS, supported radios and safe field operation; no asserted receive/transmit coverage or reliable radar detection range.
