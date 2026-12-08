# OpenRF development roadmap

This is the entry point for the existing roadmap, not a replacement or renumbering. The authoritative detailed plans are [Phase 0](docs/PHASE_0_ROADMAP.md) and the [December 4 expansion roadmap](docs/EXPANSION_ROADMAP.md). The latter already preserves all phases 1–13 and 7A–7J; it is unchanged in this release.

## Current sequence (v0.3.9)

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
| 2 | Field Journal | 2A text journal and stacked layout, 2B explicit GPS/manual location and map links, 2C local media delivered (physical capture pending); 2D historical application links delivered; 2E journal map, presence filters and private export delivered; v0.3.9 browser test correction; Phase 3 next — [subphases](docs/FIELD_JOURNAL.md) |
| 3 | Network Toolkit | Next |
| 4 | Map Intelligence | Planned |
| 5 | Offline Area Manager | Planned |
| 6 | Radio Propagation | Planned |
| 7 | Off-Grid Information & Networking | Planned |
| 8 | Automation & Notifications | Planned |
| 9 | Personal Vault | Planned |
| 10 | Satellite & Digital Radio | Planned |
| 11 | Device Ecosystem | Planned |
| 12 | Hardware Expansion | Planned |
| 13 | Platform Improvements | Planned |

Phase 7: 7A hotspot; 7B browser portal; 7C opt-in information sharing; 7D bulletin board/messaging; 7E permissions; 7F compatible repeaters; 7G self-healing Wi-Fi mesh; 7H HaLow backhaul; 7I distributed copies and selective sync; 7J optional solar/battery relay. Existing individual hotspot/network/library features are not proof of full Phase 7 completion. Ordinary clients connect via standard Wi-Fi; mesh relays require compatible hardware and alternative physical paths. See the detailed expansion plan for constraints. Vehicle diagnostics and global operating-mode switching remain deferred by preference.

Keep one subphase per cumulative patch, preserve working functionality and data, and explicitly record validation limits. Do not mark plans as implemented based on UI presence alone.
