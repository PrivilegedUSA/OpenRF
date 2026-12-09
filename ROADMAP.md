# OpenRF development roadmap

This is the entry point for the existing roadmap, not a replacement or renumbering. The authoritative detailed plans are [Phase 0](docs/PHASE_0_ROADMAP.md) and the [December 4 expansion roadmap](docs/EXPANSION_ROADMAP.md). The latter already preserves all phases 1–13 and 7A–7J. The December 9 additions below update its earlier vehicle diagnostics deferral.

## Current sequence (v0.3.28)

Phase 1A shipped in v0.2.269. All planned Phase 0A–0N and Phase 0P-A–H implementation batches have been delivered. The operator confirmed v0.2.350 installed cleanly and passed GitHub CI, and explicitly chose to defer another independent review and close the foundation development phase. v0.3.0 records that scoped decision; it is not production or security certification. See the [acceptance decision](docs/PHASE_0P_ACCEPTANCE.md) and [milestone validation](docs/RELEASE_0.3.0_TESTS.md). New-release installation and CI must be confirmed separately.

| Phase | Status |
|---|---|
| Phase 0A–0N | Planned implementation closed; residual validation tracked |
| Phase 0P-A–H | Planned remediation closed; residual validation tracked |
| v0.3.0 | Foundation development milestone; no new functionality |
| Phase 1A | Delivered v0.2.269 |
| Phase 1B | Location/time/terrain integration delivered in v0.3.1; physical GNSS validation and calibrated compass driver deferred |

Continue routine security, privacy, regression and release checks in feature patches. Track native Kiwix isolation/authentication, native installers, Windows rollback, representative large-data workloads, actual hotspot, ARM64/Pi and physical devices/power, and redistribution clearance separately. Correct significant defects when found; do not restart a general restructuring cycle solely for minor improvements. No unsafe compatibility override for untrusted archives.

## Expansion after Phase 0

| Phase | Work | Status |
|---|---|---|
| 1 | Field Toolkit | 1A and 1B software integration delivered; compass hardware follow-up |
| 2 | Field Journal | 2A text journal and stacked layout, 2B explicit GPS/manual location and map links, 2C local media delivered (physical capture pending); 2D historical application links delivered; 2E journal map, presence filters and private export delivered; v0.3.9 browser test correction — [subphases](docs/FIELD_JOURNAL.md) |
| 3 | Network Toolkit | 3A inventory, 3B connectivity diagnostics, 3C wireless channel analysis and 3D opt-in history delivered; physical network validation pending — [subphases](docs/NETWORK_TOOLKIT.md) |
| 4 | Map Intelligence | 4A regional offline repeater import and 4B regional wildfire/evacuation imports delivered; automatic feeds deferred; 4C regional earthquake events and flood areas delivered; 4D regional public lands and campground imports delivered; 4E regional water sources delivered; 4F regional road closures delivered; 4G regional hospitals and emergency shelters delivered; 4H regional hiking trails and elevation references delivered alongside existing GPX/HGT tools; 4I unified local snapshot inventory, provenance and freshness delivered; regional snapshot scope complete, automatic providers, actual coverage and field validation deferred — [subphases](docs/MAP_INTELLIGENCE.md) |
| 5 | Offline Area Manager | 5A selected-area plan and raster metadata report delivered; 5B offline state/county presets delivered; 5C illustrative raster storage estimates and map filesystem available-space checks delivered; 5D bounded persistent USGS area checkpoint delivered (other providers and trip jobs unchanged); 5E bounded single-raster structural and selected-area slot checks delivered; 5F validated side-by-side regional raster updates delivered; 5G local cross-dataset readiness inventory delivered; scoped Phase 5 software complete; broader acquisition and coverage validation deferred — [subphases](docs/OFFLINE_AREA_MANAGER.md) |
| 6 | Radio Propagation | 6A local terrain profile delivered; 6B–6F planned — [subphases](docs/RADIO_PROPAGATION.md) |
| 7 | Off-Grid Information & Networking | Planned |
| 8 | Automation & Notifications | Planned |
| 9 | Personal Vault | Planned |
| 10 | Satellite & Digital Radio | Planned |
| 11 | Device Ecosystem | Planned |
| 12 | Hardware Expansion | Planned |
| 13 | Platform Improvements | Planned |

Phase 7: 7A hotspot; 7B browser portal; 7C opt-in information sharing; 7D bulletin board/messaging; 7E permissions; 7F compatible repeaters; 7G self-healing Wi-Fi mesh; 7H HaLow backhaul; 7I distributed copies and selective sync; 7J optional solar/battery relay. Existing individual hotspot/network/library features are not proof of full Phase 7 completion. Ordinary clients connect via standard Wi-Fi; mesh relays require compatible hardware and alternative physical paths. See the detailed expansion plan for constraints. Global operating-mode switching remains deferred by preference. Vehicle diagnostics is now planned (see below).

See [roadmap outlook](docs/ROADMAP_OUTLOOK.md) for the rough remaining-work estimate, including deferred provider and hardware validation. Keep one subphase per cumulative patch, preserve working functionality and data, and explicitly record validation limits. Do not mark plans as implemented based on UI presence alone.

## December 9 user-approved roadmap additions (planned, not implemented)

- **Authorized garage door and gate control** (hardware expansion): audit existing sub-GHz and remote capabilities; prefer supported manufacturer pairing or an authorized isolated controller/relay interface; explicit enrollment, multiple saved remotes, authenticated local-only touchscreen controls, confirmation and status where hardware supports it, no access bypass, rolling-code capture/replay or unattended opening. Physical safety and supported hardware testing required.
- **OpenAutoDiag integration** (vehicle diagnostics): obtain and review the latest OpenAutoDiag source, license, dependencies, storage and existing features; preserve the standalone project and migrate incrementally into an offline-first OpenRF module. Reuse local UI, storage and hardware abstractions where compatible. Plan a dedicated Vehicle Diagnostics sidebar module with compatible OBD-II adapters, offline trouble-code reference, supported live sensor graphs, saved diagnostic sessions and vehicle profiles. Begin with read-only authorized OBD-II diagnostics and distinguish reported data from diagnoses; any existing write/control functions require separate safety review. Native adapter and vehicle validation required.

Complete the current Map Intelligence subphases before these new implementation batches. Exact placement and migration details depend on source review; no OpenAutoDiag source was supplied with this release.
