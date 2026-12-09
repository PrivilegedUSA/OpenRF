# OpenRF expansion roadmap (December 4, 2026)

This is an additional roadmap, not a replacement for previous emergency, coverage, radio or hardware plans. Planned work is not implemented until tested and documented. Global operating-mode switching is deferred by user preference. Vehicle diagnostics is now planned as an OpenAutoDiag integration; authorized garage/gate control is also planned. See the December 9 additions in [the current roadmap](../ROADMAP.md).

0. **Architecture, Security & Stability:** pause expansion after Field Toolkit 1A; see [Phase 0 roadmap](PHASE_0_ROADMAP.md). Resume remaining feature development after stability gates.

1. **Field Toolkit:** offline radio, power, electrical, navigation and outdoors calculators. Phase 1A implemented in v0.2.269 (see FIELD_TOOLKIT.md). Follow up with validated location/time/terrain integration and hardware compass when available.
2. **Field Journal:** private GPS-tagged notes, photos, voice recordings, weather metadata, observations, trips, map links, search, tags and export.
3. **Network Toolkit:** authorized network diagnostics, connection history and channel analysis.
4. **Map Intelligence:** amateur repeaters, fires, evacuation zones, earthquakes, flood zones, public lands, campgrounds, water sources, closures, hospitals, shelters, trails and elevation; timestamps and provenance.
5. **Offline Area Manager:** custom/state/county data packs, storage checks, resumable jobs, integrity, updates and readiness.
6. **Radio Propagation:** terrain profiles, Fresnel zones, line of sight and estimated coverage with assumptions and uncertainty.
7. **Off-Grid Information & Networking:**
   - 7A local Wi-Fi hotspot; 7B browser information portal; 7C opt-in maps, Kiwix and file sharing; 7D bulletin board and messaging; 7E permissions and client management.
   - 7F compatible repeaters/daisy-chain; 7G self-healing Wi-Fi mesh on compatible hardware (alternative physical paths required); 7H optional HaLow backhaul and conventional Wi-Fi client access; Ethernet as another backhaul option.
   - 7I distributed copies/caching and authorized peer synchronization; 7J dedicated optional battery/solar OpenRF Relay hardware.
   - Ordinary phones/laptops access standard Wi-Fi, not automatically mesh relay nodes. Meshtastic, MeshCore and Reticulum can supplement small messages; LoRa is not appropriate for large library/map transfers. Isolate private admin API and local records from shared portal. Nothing shared without consent. Physical hotspot, range, power and mesh testing required.
8. **Automation & Notifications:** central local rules, alerts, schedules, safety limits and visible event history.
9. **Personal Vault:** encrypted private documents/notes, backups and recovery; use established cryptography, not custom ciphers.
10. **Satellite & Digital Radio:** pass predictions and supported lawful ADS-B/AIS/APRS/WSPR/weather telemetry reception, with hardware limitations and appropriate data privacy.
11. **Device Ecosystem:** trusted pairing, selective sync, map annotations, weather and data sharing; Pocket interoperability where supported.
12. **Hardware Expansion:** thermal, environmental, lightning, radiation and precision power sensors, with calibration and hardware checks.
13. **Platform Improvements:** global search, customizable dashboard, night theme, self-test, backup/restore, encryption, storage manager, verified offline updates, plugin SDK and offline readiness checks.

Prioritize incremental releases, offline functionality, existing data preservation, actual Raspberry Pi validation and battery reliability. Phase numbers refer to this expansion roadmap, not existing separate feature roadmaps.
