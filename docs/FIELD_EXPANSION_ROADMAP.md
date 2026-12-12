# Approved remaining master roadmap — December 12, 2026

Phases 16–21 are planned, not implemented. Phase 15 initial implementation batches were delivered through v0.3.127; acceptance gates remain in the platform plan. Begin 16A, one cumulative patch per subphase. Audit existing tools before extending them; preserve offline-first operation, privacy, optional downloads and independent Pocket, RoamRF and OpenAutoDiag projects. This extends the [master roadmap](../ROADMAP.md); existing deferred work and acceptance registers remain active.

## Phase 16 — Everyday and Emergency Field Tools

- **16A Standard and scientific calculators:** offline touchscreen standard/scientific calculator, fractions and percentages in Field Toolkit.
- **16B Expanded conversions:** distance, temperature, weight, volume, speed, pressure, energy, electrical, navigation and outdoor conversions; preserve specialized RF calculators.
- **16C Camping and survival calculators:** food/water, supply endurance, fuel, hiking pace/travel time, battery/solar, wind chill and heat index; disclose assumptions.
- **16D Local music and video:** external storage, playlists, shuffle, repeat, resume, metadata/artwork, instructional videos and optional external codec/player support. Emergency and navigation audio takes priority.
- **16E Supply inventory:** food, water, medical supplies, batteries, fuel, equipment, custom categories, quantities, expiration and maintenance reminders; integrate calculators and notifications.
- **16F Trip planning and overdue alerts:** routes, destinations, departure/return, scheduled check-ins, grace periods, contacts, last-known positions/routes, previously authorized mesh/satellite notifications and accurate queued/sent/acknowledged states. Consider independent home-base monitoring; a powered-off device cannot send its own alert.
- **16G NOAA Weather Radio:** compatible SDR audio/SAME decoding, geographic/county filters, notification inbox, audible alerts, optional authorized mesh forwarding and receiver health. Consider dedicated low-power receiver hardware. Unvalidated software is not a substitute for a dedicated emergency radio.
- **16H Calendar, scheduling, alarms and timers:** offline monthly/weekly/agenda calendar, single/recurring events, upcoming dashboard widget, tasks, birthdays/anniversaries, ICS import/export, named timers/stopwatch, sunrise-relative alarms, cooking/camp timers, watch/chore rotations, optional authorized mesh shift reminders, inventory/maintenance/trip integration. Reliable backend scheduling; distinguish screen-off, suspend and power-off.
- **16I Emergency Medical ID:** opt-in, disabled by default, individually selected fields (allergies, medications, conditions, contacts and other approved data); read-only access without normal login only when enabled; optional printable wallet card/QR. Strict Vault isolation; never automatically expose to hotspot guests.
- **16J Local storm and fire-weather:** pressure trends/drop warnings, compatible lightning sensor, temperature/humidity/wind calculations using established methods, historical charts and local/audible alerts. Local estimates are not official warnings or evidence of a wildfire.
- **16K Offline tide tables:** official NOAA regional prediction downloads, preferably one or two years, station selection/favorites and existing-map markers, high/low times/heights and hourly curves when available, datum/timezone/coverage, expiration/refresh and sunrise/sunset/moon integration. Predictions are not live measurements, guaranteed levels or a primary navigation aid. Independent harmonic engine deferred.

Photo/species identification (originally 16L) is deferred.

## Phase 17 — Advanced RF and Radio Tools

- **17A RF baseline/anomaly detection:** comparable saved spectrum surveys, new/missing/changed signals, historical comparisons, preserve receiver settings and measurement conditions; no unsupported identification.
- **17B Direction finding and fox hunting:** authorized transmitter investigation, directional antenna measurements, heading-linked bearings, existing-map bearing lines, uncertainty-aware estimation; RSSI alone gives no reliable bearing or distance.
- **17C Bluetooth unwanted-tracker detection:** personal safety indicators, repeated observations and rotating identifiers; no unsupported identity claims or intrusive tracking.
- **17D Drone Remote ID:** passive compatible Wi-Fi/BLE reception; existing-map Nearby Drones layer; broadcast aircraft ID, position, altitude, speed/heading when available; freshness, limits, optional notifications, privacy-conscious retention. No interference, camera access or assumption all drones broadcast.
- **17E Winlink radio email:** investigate optional Pat client, inbox/outbox/drafts, emergency templates, gateway/transmission status; authorized operation; account, license, modem and hardware requirements.
- **17F Ham logbook and net control:** contacts, ADIF import/export, frequency/mode/callsign/signal reports, net check-ins, ICS-213 and other emergency forms, contact mapping where appropriate.
- **17G Ham exam and Morse trainer:** official Technician/General/Amateur Extra pools, practice tests/progress, Morse listening/training and offline education.

Weather satellite imagery and SatDump remain deferred until after physical development.

## Phase 18 — Communications and Interaction

- **18A Opt-in team tracking:** separate layer on existing map, participant consent, GPS accuracy/freshness/last-known location, optional history, shared waypoints/check-ins and potential Pocket interoperability.
- **18B Local voice calls:** private, secure authorized local IP calls, browser access through hotspot where practical; no internet requirement.
- **18C Local video calls:** WebRTC or appropriate open-source solution on local Wi-Fi, camera/mic permissions, bandwidth and power management. Ordinary LoRa links do not support video calls.
- **18D Group communication rooms:** authorized voice/video rooms, participant/access/privacy controls and resource limits.
- **18E Offline speech recognition:** investigate whisper.cpp or alternative, optional downloadable models, push-to-talk initially, Pi performance validation.
- **18F Voice commands/spoken responses:** offline TTS (Piper or alternative), restricted predictable commands for navigation, messaging, weather, battery, animal tracking, etc.; confirmation for sensitive actions; no transmission/destruction based solely on uncertain recognition.
- **18G Offline translation:** downloadable language packs, offline text (Argos Translate or alternative), emergency phrasebooks, large-text mode, optional received message translation, spoken conversation after speech/TTS; accuracy limitations.

## Phase 19 — Camp Life and Entertainment

- **19A Shared camp slideshow:** local hotspot uploads of photos/compatible short videos, moderation/quotas, trip albums, slideshow, optional local music, device/HDMI/projector display, strip GPS metadata from shared copies by default, export and host-controlled deletion.
- **19B Camp movie night:** local media player reuse, external display, guest voting, authorized phone remote and queue. Prioritize shared screen. Individual streaming, synchronized watch parties and transcoding experimental/deferred until hardware tests.
- **19C Turn-based board games over mesh:** shared compact protocol eventually supporting Meshtastic, MeshCore, Reticulum and local Wi-Fi. Start chess and one simpler game; checkers, four in a row, tic-tac-toe, Reversi, dots and boxes, Battleship-style and backgammon are candidates, not initial requirements. Direct messages only on mesh, explicit invitations/participation, durable state, duplicates/missing moves, acknowledgments/resync, resume after restarts/gaps; prioritize emergency traffic; reuse compatible open-source rule engines. General multiplayer party and complex card games deferred.

## Phase 20 — Comprehensive Software Review

Full regression, independent AI review, architecture/maintainability, security/privacy, dependency/license, performance/resources, database migration/recovery, offline operation/install, browser/touchscreen validation; resolve significant defects before physical deployment. Avoid endless review cycles or unnecessary rewrites.

## Phase 21 — Physical Device Development

Raspberry Pi and 7-inch 1280×800 touchscreen, safe battery management/shutdown, USB-C charging input, suitable portable solar panels, protected USB power output, independent protection/reserve, GPS/SDR/Wi-Fi/Bluetooth and supported radios, external sensors/controllers, enclosure/cooling/antennas/cabling, firmware/drivers, Raspberry Pi OS kiosk, audio/mic/camera and HDMI/projector, field endurance/calibration/reliability. Retain environmental, thermal, lightning, radiation and power sensors; radar detection; authorized remote/garage/gate control; satellite messaging; animal collars; vehicle adapters; Pocket interoperability. Consider dedicated low-power NOAA receiver. Software interfaces alone do not establish hardware support.

## Deferred expansion (not prerequisites for physical development)

Weather satellite imagery/SatDump; AI photo-based species identification; automated trail-camera wildlife classification; AI identification of tracks and droppings; general hotspot multiplayer/party games; extensive card games; advanced synchronized streaming/transcoding; dedicated audiobook/podcast features; independent harmonic tide prediction. Deferred means postponed, not rejected.
