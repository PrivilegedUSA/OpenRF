# OpenRF | Remaining development roadmap

**December 18, 2026 · H8B delivered in OpenRF v0.3.199 and Companion v0.1.2**  
**Resume at H8C.** The last physical phone test used OpenRF v0.3.196 on Windows/WSL and Companion v0.1.1 preview on a Samsung. The base controls are now in **Community → Manage → Participants & Pairing**. Use the [connection checklist](PAIRING_CONNECTION.md) with this release. QR enrollment and remembered communities are next.

## Where to resume

1. Keep the test participant ID private. Restart the Samsung app and use **Reconnect with stored key** with the same verified profile and an empty invitation field. Record whether the existing identity returns. If the listener restarted, use the current exported profile and recheck the address, port and fingerprint.
2. Try suspend → denied, resume → allowed, then revoke → denied using a disposable test participant. Repeat after a server restart. Revoke last because it invalidates the credential permanently. Confirm a missing Community grant still permits only authorized profile access.
3. Use the new Manage controls to test a predictable address and port, then simplify onboarding for a first-time guest. Keep the manual flow available in advanced diagnostics while testing. Repeat the trust tests on the finished flow.
4. Arrange access to a real iPhone and a Mac/Xcode or hosted macOS build route early. Limit this work to pairing and trust until the Android campsite test passes. Keep H9 on hold while either phone has outstanding trust tests.

**After a test session.** Stop the guest session when finished. Remove any temporary test-only firewall exception you created once testing is complete. The pairing session and the firewall rule have separate lifetimes. Never store private keys, invitation codes, real profiles, local logs or identifying test details in Git. Check the Companion source and its workflow are backed up or committed separately before switching machines.

## Progress reporting

| Scope | Initial milestones delivered | Remaining |
|---|---:|---|
| Overall | 21/24 · 87.5% | Feature Completion & Integration, Phase 20, Phase 21 |
| Feature Completion & Integration | 7/19 · 36.8% | H active, I–S follow |
| Batch H | 7/14 · 50% | H8 active, H9–H14 follow |
| H8 work packages | 2/4 · 50% | H8A and H8B delivered, H8C next, H8D pending |

The major denominator counts Phases 0–21 plus Device Security and Feature Completion. Phase 0P falls inside Phase 0. Percentages count initial milestones equally. They cannot predict effort or production readiness. H8 subdivisions are work items inside one milestone. H8A and H8B count as two of four work packages within H8. H8 remains open through physical acceptance.

For each patch report the current versions, all three fractions and percentages, current subphase, last item in the batch, tests actually run, failures, blocked physical tests, and next action. Keep one focused subphase per cumulative release. Update only the affected product. Keep independent Companion versioning, CI and source distribution in the same repository. Keep companion/ outside the Pi ZIP and updater.

## H8 evidence and limits

**Owner-reported on Samsung** — Debug APK built, installed and opened. Wi-Fi access worked after adding a narrow Hyper-V firewall rule. HTTPS verification succeeded, a one-digit fingerprint change failed, the correct profile paired, and authenticated guest API v1 reads succeeded. The displayed success supports same-session key retrieval.

**Still open on physical devices** — Stored-key reconnect after app termination and phone restart, server restart and port changes, permission loss, network interruption, explicit no-WAN operation, certificate replacement, actual wrong-peer rejection before credentials, and iPhone testing. Editing the expected pin can fail during local profile comparison. It does not exercise a different server presenting a different certificate on the wire. Keep those tests separate. No independent security certification or physical Raspberry Pi result is implied.

## H8 work packages in recommended order

### H8A · Community management on the base — [v0.3.198](RELEASE_0.3.198_TESTS.md)

- [x] At the top of the existing **Manage** tab, add **Participants & Pairing**. Show service status, active address, remaining time, start/stop, invite/cancel, QR, trusted fingerprint, public profile export and optional discovery.
- [x] Put the participant list, Community grant/remove, suspend/resume, recover, revoke and forget here. Put certificate reset and revoke-all behind explicit destructive confirmations with scope clearly stated. Preserve current owner checks and audit behavior.
- [x] Route Feed → Set up / invite participants directly to this section. Remove the Emergency detour and duplicate administration controls. Keep moderation, event administration, polls and retention in Manage. Preserve ordinary Feed access separately.
- [x] Leave library selection, temporary file sharing and the library bulletin board in Survival Library. Reuse one service and one session state. Explain a busy listener and offer an explicit switch without silently ending another session. Never move participant keys into content backups or reset existing identities during this UI change.
- [x] Verify from a fresh owner session at 1280×800 and on desktop. Invite, manage, recover and revoke without opening Emergency. Confirm library-only sharing still works, no access is granted by default, and a guest cannot use owner actions. Update search entries, help, screenshots and all pairing links together.

The v0.3.198 Linux check used authenticated Chromium sessions at 1280×800 and 1920×1080, a disposable HTTPS guest and a temporary file share. The same guest key worked after a listener restart, and the feed required a fresh session opt-in. This leaves the physical-device matrix unchanged.

### H8B · Predictable connection and useful failures — [v0.3.199](RELEASE_0.3.199_TESTS.md) and Companion v0.1.2

- [x] Add an optional saved HTTPS port per base with automatic selection still available. Report port conflicts, expired sessions, changed addresses and currently bound port. Preserve the certificate across a port-only change. Require explicit trust review on a changed address or certificate.
- [x] Separate diagnostics for profile parsing, network reachability, TLS identity/validity, invitation expiry, revoked or unavailable access, secure storage and API incompatibility. State when a failure is ambiguous. Never show keys, invitation text or raw response bodies in logs. Explain how to recover from an uncertain pairing result without repeating the request automatically.
- [x] Provide Windows/WSL development guidance for a single intended address and guest port, including cleanup. Keep the owner console on loopback. Test a busy port, stopped service, stale profile and lost Wi-Fi. Ordinary guest onboarding must require no firewall commands on the phone.

The Linux tests used loopback HTTPS and temporary credentials. The Dart client paired with the Python server, read guest v1, reconnected after restart and rejected revoked access. A separate TLS fixture presented another certificate and observed no guest HTTP requests. Socket failures and an interrupted response were simulated. Real Wi-Fi, operating-system key storage and both physical-device checks remain open.

### H8C · First visit and returning guests

- [ ] Owner chooses a participant name and permissions, then displays a short-lived, single-use pairing QR on the trusted base screen. Design a versioned invitation separate from the existing URL-only browser QR. Bind enrollment to the intended base and invitation, verify the live certificate before sending secrets, and reject expired, cancelled, reused or changed invitations. Never encode a reusable key. Offer manual confirmation if camera permission is declined.
- [ ] Target the flow **Join Wi-Fi → Scan → Confirm community → Join**. Show host, identity and requested permissions. Preserve the basic browser portal. Keep JSON, raw fingerprints and IDs out of normal interaction. Public profile import alone must never authorize a participant.
- [ ] Remember multiple bases with separate participant identities and platform-protected credentials. Reconnect to the selected trusted base when active and reachable. Treat discovery as an address hint only. Show offline, checking, access denied, last verified time and changed identity clearly. No background scanning by default.
- [ ] Add switch and forget actions. Clear that profile, local key and private cache without disturbing another community. Explain that local removal and server revocation are independent. Test two bases with the same display name, recovery, device replacement and a lost response.

### H8D · Two-phone acceptance

| Test | Samsung | iPhone | Required result |
|---|---|---|---|
| Install and open | Passed, preview | Pending | Usable on physical phone |
| Manually verified HTTPS and pairing | Passed, preview | Pending | Authorized self and capability reads |
| One-digit local pin mismatch | Rejected | Pending | No credential sent |
| Different live leaf, wrong address or invalid dates | Pending | Pending | Reject before any invitation or key bytes, verified with a controlled test endpoint |
| App and phone restart | Pending | Pending | Same participant, no new invitation |
| Base restart and changed port | Pending | Pending | Only reconnect after trusted verification |
| Suspend, resume, revoke and recovery | Pending | Pending | Server denial survives restart, old keys stay unusable |
| Wi-Fi with internet disconnected, drop and rejoin | Pending | Pending | Honest offline state, local recovery, no cloud dependency |
| Final QR, cancellation, replay, switch and forget | Pending | Pending | No cross-base access or automatic replacement of trust |

Record OS/build, test date, scenario, observed outcome and redacted evidence. Repeat affected rows after changes. The owner-approved gate requires real Android and iPhone trust evidence before native Feed and Messages development. If iPhone access is delayed, continue H8 reliability, test tooling and documentation. Do not silently advance the gate.

## Batch H through its final milestone

H1–H7 delivered the responsive portal, trust reference, remembered-address discovery, offline event and route reference caches, scoped RSVP receipts and Flutter/API foundation. Native integration still needs the following work.

| Stage | Deliverable | Exit evidence |
|---|---|---|
| H9 | Android-first chronological feed, posts, comments, reactions, direct messages, reporting/blocking, reconnect and update status. Give the base owner a participant-facing experience with explicit authorship separate from administration. | Real campsite trial with no internet, base and multiple participants. Verify access isolation, interrupted sends, recovery, battery impact and browser coexistence before major iOS work. |
| H10 | Photos, approved short clips, shared albums and slideshows, polls, movie night and game invitations. Reuse safe existing interfaces only when equivalent origin and TLS checks work. | Test quotas, metadata removal, moderation, removal, voting and safe handoff. No unrestricted embedded browser or bearer injection. |
| H11 | Organizers select routes, trails or waypoints, set time and meeting points, invite, collect RSVPs and open navigation from Start Hike. Integrate calendar, trip planning, shared route and selected offline map data. | Download before leaving, reopen out of range, show provenance and staleness, reconcile changed or cancelled hikes. Keep the main map as the shared workspace. |
| H12 | Explicit arrival and completion check-ins, local reminders, bounded pending actions and receipt reconciliation. Extend synchronization only for actions with defined outcomes. | Simulate lost responses, duplicate requests, restart, conflicts, expiry and revoked permissions. Separate pending, unknown and acknowledged. A self-report is never verified arrival. |
| H13 | iOS parity, permissions, protected storage, lifecycle, accessibility and platform distribution preparation. | Repeat core journeys on iPhone. Show active-only expectations for live updates. Android background updates are opt-in and best effort. No internet push dependency. |
| H14 | Cross-platform regression, shared API compatibility, privacy, moderation, distribution and field readiness. Final Batch H checkpoint. | Exercise older client compatibility, storage limits, recovery, signed Android release path, iOS beta/review access, filtering, reports, response ownership, blocking and contact information. Record open issues and owner decision. |

## Feature Completion & Integration after H

Keep A–G in the acceptance review. A owns the audit. B covers owner provisioning, recovery and lock behavior. C covers guest isolation and real hotspot tests. D covers multi-store backup consistency, rollback, Vault review and signed update enforcement. E–G cover social participation, moderation, shared media, events and hikes. Verify those workflows end to end with H. Close each outstanding item with evidence or a recorded disposition.

| Batch | Remaining work and evidence required |
|---|---|
| I · Team and calls | Expiring, revocable location sharing with explicit consent, accuracy and stale indicators. Verify local voice/video, group rooms, permissions, drop/rejoin and cleanup between actual devices. |
| J · Mesh and Pocket | Authenticated peer exchange, address mapping, bounded queues, receipts, duplicates and explicit gateways. Test interrupted transfers, game state resync and Pocket independence across supported transports. |
| K · Scheduling and readiness | Calendar, trips, inventory, overdue reminders, timers, watches, Medical ID and alert center. Test cancellation, sleep, clock changes, restart, privacy and duplicates. Explain powered-off limits. |
| L · Weather, media and offline knowledge | Put NOAA/SAME reception and emergency audio priority first within L. Verify known alert fixtures, stale warnings, storm/fire and tide references, media catalog, safe Kiwix isolation, model/language packs, offline speech and translation. Test with no cloud fallback. |
| M · Amateur radio | Complete licensed exam pools and updates, study progress, logbook interoperability and explicit Winlink/Pat handoff. Verify mailbox outcomes and retain physical radio checks. |
| N · Hardware adapters | Test capability negotiation, stale readings, units, service cost consent, satellite messaging receipts, sensors, power, authorized device controls and camera lifecycle using bounded fixtures. List every physical dependency separately. |
| O · Vehicles and animals | Finish supported vehicle identification, bounded diagnostics, reconnect and private export. Validate authorized collar data, duplicate handling, stale fixes, alerts, trails, safe zones and RoamRF exchange on the existing map. |
| P · Maps and navigation | Regional downloads, resume/repair, dataset provenance, nationwide storage performance, persistent layers and route comparison. Prove offline navigation, rerouting, missing tiles, stale GPS and disk-full recovery. |
| Q · RF and observations | Validate wireless discovery, receive data, spectrum, propagation and field observations. Preserve receiver identity, uncertainty and measured versus inferred data through search, maps, export and deletion. Exercise unavailable hardware. |
| R · Platform finish | Calculators including construction/material estimates, field journal capture/restore, browser isolation, touch layouts, settings, accessibility, search, large-data cleanup, diagnostics, install and packaging. Test cold offline startup. |
| S · Owner acceptance | Reconcile every group below. Record passed, needs work, hardware/provider blocked with test plan, or explicitly deferred. Resolve essential gaps or obtain owner disposition before Phase 20. |

## Phase 20 · Comprehensive Software Review

1. Freeze a candidate, inventory supported versions and dependencies, run full Python, JavaScript, Flutter, API, browser and packaging checks. Reproduce clean installs and upgrades.
2. Run independent architecture, maintainability, security and privacy review. Exercise owner/guest isolation, Vault recovery, certificate rotation, migrations, backups, updates and rollback. Review licenses and map attribution.
3. Stress offline startup, resource use, accessibility, low storage, interrupted operations and the 7-inch touchscreen layout. Reproduce and fix significant defects, rerun affected tests and document remaining limits.
4. Exit with an owner-reviewed candidate, risk register, reproducible installation, recovery instructions and a bench plan. Avoid an open-ended redesign cycle.

## Phase 21 · Physical Device Development

1. **Main unit first.** Raspberry Pi OS kiosk, 7-inch 1280×800 touchscreen, boot/recovery, locking, display sleep, audio and thermals. Check enclosure fit, connectors, antenna placement and serviceability before committing to fabrication.
2. **Power and endurance.** Validate protected battery and charging system, USB-C input, optional solar and protected output, reserve, safe shutdown and recovery. Measure the two-day target at 1–2 hours of active use per day with background loads recorded.
3. **Field hardware.** Confirm GNSS and compass, Wi-Fi/hotspot, Bluetooth, supported radios and receivers, external sensors, camera, microphone, HDMI and storage. Validate continuous NOAA reception and alert priority. Record calibration, disconnects and unsupported combinations.
4. **Optional integrations.** Test compatible satellite service, Pocket, relay/backhaul, vehicle adapters, collars, authorized controllers and specialized receivers when available. Keep unavailable modules individually marked unverified.
5. **Field sign-off.** Repeat offline travel and campsite journeys, cold start, lost power, bad GPS, interrupted communications, recovery and multi-phone operation. Publish hardware compatibility, measured limits and unresolved risks before declaring a supported configuration.

## Deliberate deferrals

Keep weather satellite imagery, AI species/track recognition, automated wildlife classification, broad party/card games, advanced synchronized streaming or transcoding, dedicated audiobook/podcast features and independent harmonic tide prediction outside the current critical path. Cached tide references, existing turn-based games and moderation remain in scope. PWA evaluation is closed. Retain basic browser access and prioritize Flutter for new social features.

## Traceability across earlier phases

Each entry maps the original scope to its follow-up batch. The source register contains the detailed evidence and acceptance conditions. Its classifications describe the breadth of each group, not a percentage of features complete.

| ID | Original phase or workstream | Follow-up | Requirement group |
|---|---|---|---|
| F01 | 0, Security | B | Owner authentication, lock, recovery |
| F02 | 0, 7, Security | C | Restricted accounts and guest service isolation |
| F03 | 0, 15 | D | Backup, restore, encryption and updates |
| F04 | 0, 15 | R | Shell, browser, diagnostics and packaging |
| F05 | 0, 17 | Q | Observations, sessions and investigation exports |
| F06 | 0, 3 | Q | Wireless and local network discovery |
| F07 | 0, 4, 5 | P | Maps, routing, GNSS and offline navigation |
| F08 | 0, 4 | P | Camera and cellular reference catalogs |
| F09 | 1, 16 | R | Offline calculators and field estimates |
| F10 | 2 | R | Field Journal |
| F11 | 4 | P | Map Intelligence reference layers |
| F12 | 5 | P | Offline Area Manager |
| F13 | 6 | Q | Radio propagation |
| F14 | 7 | C | Hotspot, sharing and local networking |
| F15 | 8, 16 | K | Automation, inventory, calendar and trip reminders |
| F16 | 9 | D | Personal Vault |
| F17 | 10 | N | Satellite and digital radio |
| F18 | 11 | J | Device ecosystem and Pocket |
| F19 | 12 | N | Hardware and sensors |
| F20 | 12 | N | Universal remote and device control |
| F21 | 13 | O | Vehicle diagnostics |
| F22 | 14 | O | Animal tracking and RoamRF |
| F23 | 15 | R | Platform storage, search and extensibility |
| F24 | 16 | L | Local media and audio arbitration |
| F25 | 16 | K | Emergency Medical ID and readiness |
| F26 | 16 | L | NOAA/SAME weather warnings |
| F27 | 0, 16 | L | Weather, storm/fire and tide references |
| F28 | 0, 17 | Q | SDR, spectrum and radio receiver |
| F29 | 17 | Q | Bearing, unwanted tracker and Remote ID |
| F30 | 0, 17 | M | Ham radio, Winlink and study |
| F31 | 0, 11, 18 | J | Mesh messaging and histories |
| F32 | 18 | I | Team check-ins and location sharing |
| F33 | 18 | I | Local voice/video and rooms |
| F34 | 18 | L | Offline speech, voice commands, translation |
| F35 | 0, 7 | L | Survival Library, education and AI |
| F36 | 0 | N | Surveillance and recording |
| F37 | 19 | F | Camp album, movie polls and games |
| F38 | 19, Community | E | Community feed and private messages |
| F39 | Community | G | Group events and shared hikes |
| F40 | Community | H | Guest browser and native Companion (PWA evaluated) |
| F41 | 0, 16, 19 | S | Explicitly postponed optional expansion |

Source records in the OpenRF repository include ROADMAP.md, docs/FEATURE_COMPLETION_REGISTER.json, docs/FEATURE_COMPLETION_PLAN.md, docs/COMPANION_NATIVE_PLAN.md and docs/FIELD_EXPANSION_ROADMAP.md. This checkpoint supersedes older next-step estimates. The H8 work packages and detailed review order are planning recommendations. Physical outcomes are recorded only where reported.
