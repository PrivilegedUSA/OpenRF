# Feature inventory — Phase 0L source review

For the current broader requirement-group review, see the [v0.3.165 module maturity audit](FEATURE_COMPLETION_AUDIT.md). This historical inventory describes the software present in v0.2.330, not independently verified physical operation. The listed sidebar workspaces are present in the frontend source. User reports and test records may provide narrower evidence; no live radio, GPS, camera or coverage measurements are implied.

| Workspace / area | Present in source | Important boundary |
|---|---|---|
| Overview / Analysis / Sessions / Saved | Local observation, survey and session management, history and exports, private aggregate Bluetooth tracker-marker review, experimental aircraft-only Remote ID sample | Receiver location and signal measurements do not establish emitter identity/location |
| Map / Trips & Maps | MapLibre offline regional vectors, fallback renderer, overlay catalog, routing and offline map tooling | Full regional data/routing requires installed data or explicit online provider; no guaranteed camera avoidance or route accuracy |
| Signal Viewer / Radio Receiver | Spectrum/capture/survey, strict saved-sweep baseline comparison, manual authorized beacon bearing exercises and bounded receive tools | Compatible SDR, native utilities and drivers required; not all frequencies or live hardware validated |
| Ham Radio | Profiles, CAT, APRS, audio/operating interfaces and safety controls | Native hardware, transmit permissions, calibration and bench tests still required |
| Hardware | Inventory, optional driver and sensor connections | WSL does not inherently expose built-in Windows radios or monitor mode |
| Meshtastic / MeshCore / Reticulum | Independent messaging managers, histories and supported connection workflows | Actual delivery needs compatible transport and acknowledgement; no invented delivery |
| Mesh Network / cellular overlays | Public directories, coverage reference/import and management | Provider-reported/model coverage and public locations are not live detections |
| Emergency / Survival Library | Local readiness, check-ins, packs, backup, library/index, optional native reading, education and AI integration | Optional Kiwix/Kolibri/Ollama require setup; native Kiwix troubleshooting/isolation unresolved; no automatic rescue or online AI guarantee |
| Surveillance | Local inventory, optional camera preview, motion, recording and scheduling | Requires compatible devices and native tools; use authorized cameras; physical validation separate |
| Weather Station | Manual and compatible gateway/serial/receiver readings, saved sessions | Report source and age; no sensor implied by dashboard presence |
| Field Toolkit | Offline radio, power, navigation, outdoors, camping, standard/scientific, conversions and construction calculators; explicit local GNSS, device clock and HGT point lookup (1B) | Estimates; supported GPSd receiver and imported HGT required; compass unsupported |
| Network Toolkit | Explicit passive Linux interface, address, default route and resolver inventory | No reachability test, history, scan or Windows host inventory; optional iproute2 |
| Field Journal | Local text entries, GPS/manual location, bounded photo/audio attachments (2A–2C) | Main private SQLite database, not separately encrypted; physical capture pending, export planned |
| Web Browser | Restricted preview, tabs/bookmarks, optional native desktop shell | Not a general unrestricted browsing engine; native Electron validation remains open |
| App Settings | Preferences and feature configuration | Local/session storage is explicit; not a single export of all data |

See the [guide index](README.md) for feature-specific setup and [expansion roadmap](EXPANSION_ROADMAP.md) for planned work. Existing hotspot, sharing and network functions do not establish the planned Phase 7 multi-hop network or portable relay hardware. Public and private data must remain separate; no automatic uploads of investigation records.

- [Camp album & slideshow (19A)](CAMP_ALBUM.md): temporary host-reviewed photos, local clip preview and explicit album export/import; no guest uploads yet.
- [Feature Completion & Integration](FEATURE_COMPLETION_PLAN.md): approved full-module audit and essential integration work before Phase 20.
