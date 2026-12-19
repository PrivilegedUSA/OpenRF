# OpenRF changelog

Recent releases (v0.2.320 onward). Earlier entries are archived in original order; overlapping version ranges reflect the original branch history, not duplicate releases. See the [release validation index](docs/releases/README.md).

## Historical changelog index

- [Part 01 — v0.2.269–v0.2.319](docs/changelog/PART_01.md) (60 entries)
- [Part 02 — v0.2.195–v0.2.271](docs/changelog/PART_02.md) (60 entries)
- [Part 03 — v0.2.125–v0.2.194](docs/changelog/PART_03.md) (60 entries)
- [Part 04 — v0.2.19–v0.2.101](docs/changelog/PART_04.md) (60 entries)
- [Part 05 — v0.2.0–v0.2.173](docs/changelog/PART_05.md) (60 entries)
- [Part 06 — v0.2.174–v0.2.177](docs/changelog/PART_06.md) (4 entries)

## OpenRF v0.3.200 — H8C Companion invitations and saved communities

- Keep the 30-minute default and add 4, 8, 12, 24 hours or Until stopped. A restart leaves pairing off. File sharing retains the two-hour maximum and invitations retain the five-minute maximum.
- Create one-time Companion QR invitations under Community → Manage. Choose the guest name, community label and access. Keep browser access separate and profile-only access as the default.
- Companion v0.1.3 adds camera scanning, confirmation and foreground reconnect for saved communities. The separate app archive includes its own tests and release notes.
- See [release checks and limits](docs/RELEASE_0.3.200_TESTS.md).

## OpenRF v0.3.199 — H8B Predictable guest HTTPS and connection diagnostics

- Save an optional HTTPS port for Community pairing on this base. Leave it blank for automatic selection. A failed start keeps the previous preference and never silently changes the port.
- Show the actual endpoint, expired service and invitation states, and changes to the address, port or certificate. Retain the certificate across port-only changes.
- Pair with the separately distributed Companion v0.1.2 for connection diagnostics and recovery after a lost response. Guest API v1 is unchanged. See [setup and troubleshooting](docs/PAIRING_CONNECTION.md) and [validation and limits](docs/RELEASE_0.3.199_TESTS.md).

## OpenRF v0.3.198 — H8A Community participant management

- Move setup, invitations, public trust files, discovery, permissions and recovery to Community → Manage → Participants & Pairing. Link directly from the Feed and feature search.
- Keep file sharing, bulletin boards and portable library tools in Survival Library. Show the other session as busy and require an explicit stop before switching. Reject a stale stop if the active session changed.
- Move post, comment and reported-message review to Manage alongside existing Community controls. Preserve identities, guest API v1, opt-in grants and the separate Companion project. See [validation and limits](docs/RELEASE_0.3.198_TESTS.md).

## OpenRF v0.3.197 — Remaining roadmap and Samsung checkpoint

- Record owner-reported Samsung preview results, Community → Manage placement, H8–H14 acceptance, A–S follow-up, all 41 groups and Phases 20–21. Planning only. See [roadmap](docs/REMAINING_ROADMAP.md) and [validation](docs/RELEASE_0.3.197_TESTS.md).

## OpenRF v0.3.196 — H7 Companion Flutter source and guest API contract

- Publish guest API v1 OpenAPI with all 37 guest operations, 62 model schemas, shared validation fixtures, real HTTPS contract tests and deterministic Dart model generation. No new routes or runtime dependencies.
- Separate independently versioned Flutter Companion source overlay, unpaired mobile navigation, local address review, secure transport/storage adapter boundaries, its own CI and platform bootstrap. Exclude mobile project/workflow from Pi ZIP. No native build or physical acceptance claimed.
- Record Flutter approval, PWA non-selection, app-first reuse safeguards, offline notification constraints, platform distribution and moderation requirements. H8 physical Samsung/iPhone trust acceptance precedes Android-first H9 and campsite testing. See [native plan](docs/COMPANION_NATIVE_PLAN.md) and [validation](docs/RELEASE_0.3.196_TESTS.md).

## OpenRF v0.3.195 — H6 explicit RSVP synchronization and atomic receipts

- Add a narrow participant-only RSVP prepare/submit/receipt protocol with server-generated, credential-bound five-minute intent proofs, expected own RSVP revisions including withdrawal, one active session epoch and atomic RSVP/revision/receipt commit. Exact duplicate submissions return matching historical receipts while authorized; changed intents, stale revisions, expired/fenced operations and invalid credentials fail closed.
- Add a private one-slot Linux reference tool that requires explicit retention and send confirmation, records unknown status durably before a single submit, and supports explicit receipt lookup and local status/clear. No automatic retry, background queue, arrival/check-in, message delivery or native application.
- Add bounded ledger retention and new-session fencing, including stopped-app restore/recovery behavior. A new listener deliberately invalidates old receipt lookups and intents; current RSVP can be inspected, but previous unknown outcomes must not be assumed. Existing direct browser and guest RSVP APIs still work. See [RSVP protocol](docs/COMPANION_RSVP.md) and [validation](docs/RELEASE_0.3.195_TESTS.md).

## OpenRF v0.3.194 — H5 offline shared hike geometry and synchronization design

- Add optional, separately consented caching of one selected shared hike geometry in the existing scoped and expiring reference cache. Preserve route segment gaps and unverified source labels; validate point count, bounds, distance, source, revision and association with a current authorized event. Offline schedule output stays geometry-free; explicit offline-route read is historical only.
- Add opaque content revisions to authorized guest event summaries and route response envelopes, with no new endpoints or database migration. Compare the listing, downloaded route and rechecked listing; avoid retaining geometry across changed, cancelled, removed or unavailable routes. Earlier event-only snapshots stay readable.
- Specify future durable [action idempotency, conflict and acknowledgement protocol](docs/COMPANION_ACTION_SYNC.md) without enabling a mutation queue, automatic replay, live navigation or a native app. See [route cache](docs/COMPANION_ROUTE_CACHE.md) and [validation](docs/RELEASE_0.3.194_TESTS.md).

## OpenRF v0.3.193 — H4 opt-in offline Companion event snapshot

- Add a Linux reference cache and explicit refresh/offline/clear workflow for a bounded group event schedule and unverified shared-route labels. Scope to the independently verified base IP/certificate and participant; retain no bearer keys, route geometry, messages, media, attendance or check-ins.
- Refresh authenticates the participant and effective event grant before and after the HTTPS listing; replace the single private plaintext snapshot atomically, clear on observed access denial, and always identify offline content as historical with a 24-hour read limit. No background sync, write queue, replay or new API routes.
- Document [cache operation, privacy boundaries and remaining work](docs/COMPANION_CACHE.md) and [validation](docs/RELEASE_0.3.193_TESTS.md). Native mobile apps, secure storage, actual offline route geometry and mutation idempotency remain open.

## OpenRF v0.3.192 — H3 opt-in Companion discovery and reconnection

- Add an owner-confirmed, default-disabled UDP port hint to the isolated pairing session at its selected private IPv4 address. Fixed equal-size nonce-correlated packets, global rate cap, no content, credentials, participant or identity metadata; listener stops with session expiry and stop.
- Extend the reference client/probe with explicit same-address port lookup followed by original certificate and TLS verification before HTTP. No scanning, broadcast, changed IP/leaf, automatic retry or persistent profile edits. Existing guest/owner route inventory and data schemas remain intact.
- Document [native Companion architecture and discovery](docs/COMPANION_DISCOVERY.md) and [validation](docs/RELEASE_0.3.192_TESTS.md). Wider discovery, native mobile development and physical networking acceptance remain open.

## OpenRF v0.3.191 — H2 Companion trust profiles and reference interoperability

- Export public-only base connection profiles on the existing private participant-pairing page. Independent owner fingerprint verification, exact leaf, private IPv4, and same-identity port refresh are explicit; no invitations or credentials in exported profiles.
- Add a local Python reference client/probe for verified TLS, one-time pairing and own profile/capabilities reads. No redirects, HTTP fallback, automatic retries, credential files, CA installation or extra dependencies. Existing browser flow, guest permissions and private owner routes unchanged.
- See [Companion trust](docs/COMPANION_TRUST.md) and [validation](docs/RELEASE_0.3.191_TESTS.md). Native mobile apps, platform trust and discovery remain open.

## OpenRF v0.3.190 — H1 mobile Community browser and Companion foundation

- Reorganize the isolated guest pages into a responsive, script-free social feed and consistent navigation for messages, albums, polls, games and events; sign out from any participant page. Improve form sizing, card spacing and empty states.
- Add authenticated guest v1 capabilities discovery reflecting effective per-participant access and optional photo uploads; no owner API routes or changes to grant enforcement, TLS, browser cookie scope, persistence or dependencies. See [mobile guest portal](docs/GUEST_MOBILE.md) and [validation](docs/RELEASE_0.3.190_TESTS.md).
- Keep PWA caching/installation, native clients, discovery, secure mobile trust enrollment, queued mutations and real-device acceptance open.

## OpenRF v0.3.189 — CI TLS result typing correction

- Separate the generated TLS context result from the subprocess result variable to eliminate incompatible assignment and return types under strict mypy. No security behavior or quality configuration changes. See [validation](docs/RELEASE_0.3.189_TESTS.md). H1 remains next.

## OpenRF v0.3.188 — CI TLS typing correction

- Annotate the existing TLS helper with Path inputs and a tuple of SSLContext and fingerprint string. Keep strict mypy scope and pinned development tools unchanged. No runtime behavior or dependency changes. See [validation](docs/RELEASE_0.3.188_TESTS.md). H1 remains next.

## OpenRF v0.3.187 — CI map regression correction

- Supply the existing shared-route focus flag to the isolated map performance fixture. Extend shared route tests to cover delayed style readiness and cancellation. Reconcile the stale shell title source hash against the intentional v0.3.177 Community title addition. All 354 JavaScript regression scripts passed locally. No runtime feature changes. See [validation](docs/RELEASE_0.3.187_TESTS.md). H1 remains next.

## OpenRF v0.3.186 — CI inventory regression correction

- Reconcile the library and global route count assertions with the C3 owner recovery endpoint and the optional extras inventory with F1 Community media. Preserve exact count and body-mode checks; explicitly verify the recovery handler and Pillow requirement. No application behavior change. See [validation](docs/RELEASE_0.3.186_TESTS.md). H1 remains next.

## OpenRF v0.3.185 — Feature Completion G3: Participant check-ins

- Host opens/closes voluntary attendance for events; authorized guests report arrival, completion or withdraw their own report. Named roster is private to the host; no GPS or verified attendance. See [validation](docs/RELEASE_0.3.185_TESTS.md).

## OpenRF v0.3.184 — Feature Completion G2: Shared hiking routes

- Host can attach or replace a selected imported GPX trail as a persistent Community hike snapshot, open it on the existing Map and remove sharing. Authorized guests can download GPX or retrieve the route JSON. Cancellation prevents new downloads; already downloaded copies remain. No automatic tracking or turn-by-turn guidance. See [validation](docs/RELEASE_0.3.184_TESTS.md).

## OpenRF v0.3.183 — Feature Completion G1: Group events & account icon

- Host-published gatherings and hikes, explicit meeting time/point, authenticated participant RSVP, aggregate results, cancellation and removal; local persistent storage and isolated browser/API access. No route sharing or check-in verification yet.
- Reduce the account silhouette from 24 to 20 pixels, preserving its 44-pixel touch target and the existing header alignment. See [validation](docs/RELEASE_0.3.183_TESTS.md).

## OpenRF v0.3.182 — Owner feedback: Community layout and login polish

- Feed-first owner Community workspace with separate Manage view, responsive card spacing, author cards, comments, reaction totals and on-demand approved photo previews. Owner participation remains unimplemented; guest browser interactions unchanged.
- Filled three-person Community sidebar icon, filled account silhouette, and a clock/battery group centered over the main content area on ordinary pages; preserve the map overlay layout.
- Expired login form returns to a fresh sign-in page without authenticating; external top-level browser navigation to the Personal/Shared owner shell and login permitted without relaxing API, form or embedding guards. [Validation](docs/RELEASE_0.3.182_TESTS.md).

## OpenRF v0.3.181 — Feature Completion F4: Community game invitations

- Add persistent, participant-scoped chess and tic-tac-toe invitations using the existing ORF1 game codes, explicit recipient consent, cancellation and cleanup. Respect Community grants and message blocks; expose only aggregate invitation count in owner status.
- Add phone-browser invitation forms and Camp Games/Community workflow guidance. Existing standalone game rules and manual direct-message transport unchanged; no guest game boards or automatic mesh transport. See [validation](docs/RELEASE_0.3.181_TESTS.md).

## OpenRF v0.3.180 — Feature Completion F3: Community polls & movie night

- Host-published persistent polls with changeable per-identity votes, aggregate results, close/delete controls and movie candidate publication from the existing Media player. [Guide](docs/COMMUNITY.md), [validation](docs/RELEASE_0.3.180_TESTS.md).

## OpenRF v0.3.179 — Feature Completion F2: Community shared albums

- Add persistent collaborative albums referencing approved photos, contributor consent, creator/host moderation, manual browser slideshows, and automatic membership cleanup on photo deletion. No duplicate photo storage or timed playback. [Guide](docs/COMMUNITY.md), [validation](docs/RELEASE_0.3.179_TESTS.md).

## OpenRF v0.3.178 — Feature Completion F1: Community photo foundation

- Add bounded JPEG/PNG post attachments with optional Pillow normalization, metadata removal, explicit host review, participant authorization, persistent storage and retention cascade. No video, album or media backup yet. [Guide](docs/COMMUNITY.md), [validation](docs/RELEASE_0.3.178_TESTS.md).

## OpenRF v0.3.177 — Feature Completion E4: Community management

- Add a dedicated owner Community page with shared-feed export (no private messages, reports or credentials), content counts and paused-only previewed age-based cleanup preserving pending reports and active threads. No automatic deletion or restore. [Guide](docs/COMMUNITY.md), [validation](docs/RELEASE_0.3.177_TESTS.md).

## OpenRF v0.3.176 — Feature Completion E3: direct messaging and moderation

- Add bounded persistent direct messages with authenticated sender/recipient scope, explicit recipient reports, bilateral send blocking, sender removal and host report resolution. Guest browser and API support; no E2EE, content export or native acceptance claim. [Guide](docs/COMMUNITY.md), [validation](docs/RELEASE_0.3.176_TESTS.md).

## OpenRF v0.3.175 — Feature Completion E2: Community interactions

- Persistent bounded comments and reactions, author-only post edits with timestamps, author/host comment removal and transactional post-child deletion. Existing keys and posts retained; [guide](docs/COMMUNITY.md), [validation](docs/RELEASE_0.3.175_TESTS.md).

## OpenRF v0.3.174 — Feature Completion E1: Community foundation

- Persistent local text feed, individual Community grants, session opt-in, authenticated authorship, paging, participant deletion and host moderation. Existing C2/C3 keys retained. [Guide](docs/COMMUNITY.md), [validation](docs/RELEASE_0.3.174_TESTS.md).

## OpenRF v0.3.173 — Feature Completion D4: verified update trust

- Add optional `tools/trusted_release.py` for one-time independent key enrollment, private persistent trust, locked version-floor and exact accepted-digest enforcement, verification and explicit verified staging. No production key, automatic install or Windows updater enforcement. [Guide](docs/OFFLINE_RELEASE_UPDATES.md), [validation](docs/RELEASE_0.3.173_TESTS.md).

## OpenRF v0.3.172 — Feature Completion D3: Personal Vault recovery validation

- Add offline read-only `vault_recovery` to authenticate exported or isolated recovered Vault ciphertext and validate the record schema; optionally compare all decrypted records across different ciphertext and passphrases without displaying contents. Reject unsafe file types, links, changed inputs and insecure terminal fallback. Test disposable restore, rotation and encrypted multi-store backup recovery. No overwrite, format change or claim of production security. [Guide](docs/PERSONAL_VAULT.md), [validation](docs/RELEASE_0.3.172_TESTS.md).

## OpenRF v0.3.171 — Feature Completion D2: controlled restoration and rollback

- Add stopped-app `local_restore` with D1 archive/copy revalidation, exact database schema matching, reviewed source and target hashes, typed confirmation, private durable pre-replacement copies and atomic main-file replacement. Rollback preserves displaced newer records in a fresh safety copy. Acquire the recovery lock before normal CLI database initialization; reject unsafe lock files. External stores and authorization files are untouched; no multi-store restore. [Guide](docs/BACKUP_AND_TROUBLESHOOTING.md), [validation](docs/RELEASE_0.3.171_TESTS.md).

## OpenRF v0.3.170 — Feature Completion D1: backup and recovery rehearsal

- Add read-only `local_recovery --check-copy` to reauthenticate and revalidate the original archive, completion receipt, exact recovered inventory, file hashes, private permissions and SQLite quick checks. Report per-group checks and excluded stores without starting services or replacing live data. [Guide](docs/BACKUP_AND_TROUBLESHOOTING.md), [validation](docs/RELEASE_0.3.170_TESTS.md).

## OpenRF v0.3.169 — Feature Completion C3: guest onboarding and recovery

- Add public-only validated TLS certificate export, stopped-only certificate reset with prior global participant revocation, and confirmed lost-key recovery retaining participant identity. Pending/expired/cancelled recovery never restores old keys; C2 keys otherwise remain valid. Mobile trust and operational acceptance remain open. [Guide](docs/GUEST_PAIRING.md), [validation](docs/RELEASE_0.3.169_TESTS.md).

## OpenRF v0.3.168 — Feature Completion C2: guest security, trust and permissions

- Persist pairing-only TLS identity per address, refuse corrupt/mismatched/near-expiry certificates, support explicit suspend/resume, revoke all, forget revoked records and browser sign-out. Separate guest credentials from content backup; C1 keys intentionally require re-pairing. Legacy sharing unchanged. [Guide](docs/GUEST_PAIRING.md), [validation](docs/RELEASE_0.3.168_TESTS.md). Real mobile trust enrollment remains open.

## OpenRF v0.3.167 — Feature Completion C1: participant pairing foundation

- Adds explicit isolated HTTPS participant-only listener, one-use invitations, durable hashed participant keys, self-profile guest v1 API, responsive join/reconnect page and owner revocation controls. No shared content or private admin access. Existing library sharing remains separate. [Guide](docs/GUEST_PAIRING.md), [validation](docs/RELEASE_0.3.167_TESTS.md). C trust and operational acceptance remain open.

## OpenRF v0.3.166 — Feature Completion B: owner bootstrap and authentication

- Add explicit OS-owner-authorized browser first-run setup with a short-lived, single-use terminal code, local device name and confirmed password. Add durable, bounded restart-persistent password/PIN/restricted-account attempt counters across login and credential-change forms; preserve developer token and guest isolation. Explicit OS-owner recovery restores Personal mode, removes PIN and clears the ledger; password prompt retries invalid entries. No native kiosk or guest listener changes. [Security guide](docs/DEVICE_SECURITY_PLAN.md), [validation](docs/RELEASE_0.3.166_TESTS.md).

## OpenRF v0.3.165 — Feature Completion A: module maturity audit

- Review baseline source and earlier acceptance registers; add a 41-group completion register covering Phases 0–19, Device Security and Community, all current workspace fragments and private route groups. Record observed scope, unresolved gates and proposed dependency order; add structural coverage checks to the regression suite. No new runtime feature, security policy, database or dependency. [Audit](docs/FEATURE_COMPLETION_AUDIT.md), [validation](docs/RELEASE_0.3.165_TESTS.md).

## OpenRF v0.3.164 — Device Security F: graphical device integration

- Add owner-password-confirmed graphical device name, idle and lock-page visual dim timeouts; enable Open mode with typed confirmation alongside Personal and Shared. Persist private per-port settings, revoke sessions on timeout/mode changes, and extend session monitoring to account and profile pages and Open-mode shell. Browser dimming is not physical power control. Document recovery/backup boundaries and carry forward outstanding first-run, role/module and hardware/security acceptance. Record Group Events and approved native Android/iOS OpenRF Companion within Feature Completion & Integration. [Security guide](docs/DEVICE_SECURITY_PLAN.md), [validation](docs/RELEASE_0.3.164_TESTS.md).

## OpenRF v0.3.163 — Device Security E: restricted local accounts

- Introduce Shared mode, owner-managed standard and guest identities, role-bound revocable sessions, owner-only API and console, restricted profile pages and standard-user password changes. Account reset, role change and removal revoke affected sessions. Personal and Open modes remain available. Correct the sidebar: App Settings is fixed immediately below the scrollable workspace list, with all connection/privacy status text beneath it and no active stripe. [Security guide](docs/DEVICE_SECURITY_PLAN.md), [validation](docs/RELEASE_0.3.163_TESTS.md). Shared services and guest portal identity integration remain outstanding.

## OpenRF v0.3.162 — Device Security D follow-up: PIN keypad and My Account

- Allow 4–10 digit PINs (six or more recommended), reject simple patterns, and apply five-minute PIN cooldown after five failed checks. Add dedicated touchscreen numeric keypad with password fallback and friendly terminal validation retries. Move account actions to a top-right My Account menu and add authenticated password/PIN changes without restarting; reauthenticate with owner password and revoke all browser sessions after successful changes. App Settings is the last sidebar control and no longer has an active stripe. [Security guide](docs/DEVICE_SECURITY_PLAN.md), [validation](docs/RELEASE_0.3.162_TESTS.md). Shared mode and multi-user authorization remain next.

## OpenRF v0.3.161 — Device Security D: browser session lock

- Manual session revocation, configurable server-enforced idle expiration, local clock lock screen and opt-in Medical ID link. Open mode stays credential-free; native kiosk/display power controls remain pending. [Security guide](docs/DEVICE_SECURITY_PLAN.md), [validation](docs/RELEASE_0.3.161_TESTS.md).

## OpenRF v0.3.160 — Device Security C: PIN and browser modes

- Optional local PIN, explicit persisted Open/Personal modes, OS-owner recovery resets PIN and mode; retain private sessions and developer token. Rename Camp Community to Community and plan browser/PWA/native companion guest access. [Security guide](docs/DEVICE_SECURITY_PLAN.md), [validation](docs/RELEASE_0.3.160_TESTS.md).

## OpenRF v0.3.159 — Device Security B: native owner sign-in

- Branded local sign-in page, bounded revocable cookie sessions, same-origin form protection and sign-out; reuse existing verifier and preserve separate developer token. Graphical provisioning, device naming and lock screens remain pending. Add camp community feed, posts/comments, media, host polls/slideshows and optional direct messaging to [Feature Completion](docs/FEATURE_COMPLETION_PLAN.md). [Validation](docs/RELEASE_0.3.159_TESTS.md).

## OpenRF v0.3.158 — Device Security A: reusable browser password and architecture

- Interactive source launch provisions a reusable local browser password; subsequent starts use the private salted verifier. Existing tooling token and loopback/guest boundaries retained. No manual token retrieval for configured browser testing. Device setup, session login, PIN and lock-screen authorization remain planned. [Plan](docs/DEVICE_SECURITY_PLAN.md), [validation](docs/RELEASE_0.3.158_TESTS.md).

## OpenRF v0.3.157 — Phase 19C initial camp games

- Offline chess and tic-tac-toe, manual direct-message invitations, numbered moves, acknowledgments, replay validation and explicit save/resume. No automatic radio sends or peer authentication. [Guide](docs/CAMP_GAMES.md), [validation](docs/RELEASE_0.3.157_TESTS.md). All three Phase 19 initial batches delivered; next Device Security & User Management.

## OpenRF v0.3.156 — Phase 19B host-controlled camp movie night

- Local video candidates with public titles, explicit poll notice, matching ballot tallies from the existing authenticated HTTPS guest board, playlist selection and fullscreen video. No automatic publication, per-person vote identity, remote commands or phone streaming. [Guide](docs/CAMP_MOVIE_NIGHT.md), [validation](docs/RELEASE_0.3.156_TESTS.md). Next 19C.

## OpenRF v0.3.155 — Phase 19A host-reviewed camp album

- Local photo review, re-encoding, timed slideshow, bounded album export/import and muted short-clip preview. Guest uploads and persistent/video albums remain outstanding. [Guide](docs/CAMP_ALBUM.md), [validation](docs/RELEASE_0.3.155_TESTS.md). Owner approved [Feature Completion & Integration](docs/FEATURE_COMPLETION_PLAN.md) after Device Security and before Phase 20. Next 19B.

## OpenRF v0.3.154 — Phase 18G offline translation

- Built-in English–Spanish phrasebook, reviewed transcript handoff and optional bounded local Argos CLI translation. No engine/model bundled or automatic download. [Guide](docs/OFFLINE_TRANSLATION.md), [validation](docs/RELEASE_0.3.154_TESTS.md), [maturity assessment](docs/RECENT_FEATURE_MATURITY.md). All seven Phase 18 initial batches delivered; next 19A.

## OpenRF v0.3.153 — Phase 18F reviewed voice commands

- Exact allowlisted command review and confirmation, workspace shortcuts, local clock and Linux battery responses, and explicit playback through browser-reported local English voices only. No transmission, deletion, arbitrary command execution or remote voice fallback. [Guide](docs/VOICE_COMMANDS.md), [validation](docs/RELEASE_0.3.153_TESTS.md). Next 18G.

## OpenRF v0.3.152 — Phase 18E experimental offline speech recognition

- Adds optional configured whisper.cpp CLI adapter, bounded microphone capture and explicit local transcription; no cloud fallback, model download, history or command execution. [Guide](docs/OFFLINE_SPEECH.md), [validation](docs/RELEASE_0.3.152_TESTS.md). Next 18F.

## OpenRF v0.3.151 — Phase 18D experimental private group calls

- Adds a bounded three-participant manual WebRTC room, invitation envelopes, individual peer controls and shared muted capture. No authenticated signaling, guest access or recording. [Guide](docs/LOCAL_VOICE.md), [validation](docs/RELEASE_0.3.151_TESTS.md). Next 18E.

## OpenRF v0.3.150 — Phase 18C experimental local video calls

- Extends manual local WebRTC pairing with bilateral video opt-in, separate camera send/preview and peer viewing controls, reduced capture resolution/frame rate and cleanup on exit. Audio-only and guest isolation preserved. [Guide](docs/LOCAL_VOICE.md), [validation](docs/RELEASE_0.3.150_TESTS.md). Next 18D.

## OpenRF v0.3.149 — Phase 18B experimental local voice calls

- Explicitly paired audio-only WebRTC between two authorized browser sessions, manual offer/answer, host-only private IPv4/mDNS candidate exchange, muted microphone on start and explicit playback, no recording or configured relay. Guest access unchanged. [Guide](docs/LOCAL_VOICE.md), [validation](docs/RELEASE_0.3.149_TESTS.md). Next 18C.

## OpenRF v0.3.148 — Phase 18A local team check-ins

- Temporary participant-approved manual check-ins and agreed meeting points on existing Map, report accuracy/time, freshness and clearing; no live tracking or peer exchange. [Guide](docs/TEAM_CHECKINS.md), [validation](docs/RELEASE_0.3.148_TESTS.md). Approved [Device Security & User Management](docs/DEVICE_SECURITY_PLAN.md) workstream added before Phase 20. Next: 18B.

## OpenRF v0.3.147 — Phase 17G ham study and Morse trainer

- Offline original practice examples for three classes, optional bounded NCVEC text import, progress counter exchange and local Morse audio practice. Complete official pools and figure support outstanding. [Guide](docs/HAM_STUDY.md), [validation](docs/RELEASE_0.3.147_TESTS.md). All seven Phase 17 initial batches delivered; next 18A.

## OpenRF v0.3.146 — Phase 17F ham logbook and net control

- Add persistent operator-reported QSO, net participant and ICS-213-style records, search, edits, deletion and bounded ASCII ADI import/export. No transmission or callsign lookup. [Guide](docs/HAM_LOGBOOK.md), [validation](docs/RELEASE_0.3.146_TESTS.md). Next: 17G.

## OpenRF v0.3.145 — Phase 17E local Winlink mailbox

- Private persistent drafts, staged unsent outbox, operator-reported incoming messages and manual Pat handoff; no client execution or transmission. [Guide](docs/WINLINK_MAIL.md), [validation](docs/RELEASE_0.3.145_TESTS.md). Next: 17F.

## OpenRF v0.3.144 — Phase 17D aircraft-only Remote ID sample

- Opt-in legacy BLE location-property decoding and short-lived existing-map overlay; no operator data, identifiers or tracking history. Shared scan lock/rate limit and no save receipt. See [guide](docs/DRONE_REMOTE_ID.md) and [validation](docs/RELEASE_0.3.144_TESTS.md). Next: 17E Winlink radio email.

## OpenRF v0.3.143 — Phase 17C Bluetooth tracker safety review

- Add experimental aggregate FCB2 service-data marker reporting from the existing user-requested BlueZ discovery and a bounded private review. No identifier correlation, background scans, location history, automatic saves or tracker identity claims. [Guide](docs/TRACKER_SAFETY.md), [validation](docs/RELEASE_0.3.143_TESTS.md).

## OpenRF v0.3.142 — Phase 17B authorized bearing exercises

- Add private manual fixed-beacon exercise with true heading, antenna offset, angular and positional uncertainty, frequency and UTC observations. Compare two to eight bearings in a bounded local plotting window; display observer positions, bearing lines and conditional overlap on the existing map, without source pins or confidence claims. Explicit JSON export; no receiver or GPS actions. [Guide](docs/RF_BEARING.md), [validation](docs/RELEASE_0.3.142_TESTS.md).

## OpenRF v0.3.141 — Phase 17A saved RF baseline comparisons

- Add strict, on-demand pairwise comparison of completed saved RTL-SDR sweeps with matching settings, frame counts and exact grids; require operator-confirmed conditions and explicit thresholds. Report cutoff crossings and relative dB changes, not signal identification or absence. Export private JSON including settings and setup note. Existing general comparison and history retained. [Guide](docs/RF_BASELINE.md), [validation](docs/RELEASE_0.3.141_TESTS.md).

## OpenRF v0.3.140 — Phase 16N natural-building materials and mix planning

- Add six offline tools for ingredient ratios, adobe and compressed earth block trial yields, cob and plaster finished-volume planning and measured linear shrinkage. Include source-attributed reference notes, explicit mass/loose-volume basis and blank trial measurements. Close Phase 16 initial batches; retain deferred items and acceptance requirements. [Guide](docs/FIELD_TOOLKIT.md), [validation](docs/RELEASE_0.3.140_TESTS.md).

## OpenRF v0.3.139 — Phase 16M construction geometry and material estimators

- Add 13 offline construction calculators to Field Toolkit using explicit decimal feet/meters, editable product coverage/yield, waste allowance and rounded purchase quantities. Simple geometry and quantity planning only; no structural or cut-list design. [Guide](docs/FIELD_TOOLKIT.md), [validation](docs/RELEASE_0.3.139_TESTS.md).

## OpenRF v0.3.138 — Phase 16K offline tide tables

- Add explicitly downloaded NOAA high/low and optional hourly station-year prediction packs, favorites, daily UTC tables and charts, saved-station map markers and approximate solar/lunar context. Atomic refresh, bounded downloads, no live water-level claim. See [guide](docs/OFFLINE_TIDE_TABLES.md), [validation](docs/RELEASE_0.3.138_TESTS.md).

## OpenRF v0.3.137 — Phase 16J storm and fire-weather estimates

- Add on-demand source-tagged pressure change, atmospheric vapor pressure deficit, combined user-defined temperature/humidity/sustained-wind threshold checks, optional local chime and explicit operator inbox notice. Reuse existing pressure chart and authorized one-shot lightning bridge. No official warning, fire detection, background monitoring or new sensor protocol. See [guide](docs/STORM_FIRE_WEATHER.md), [validation](docs/RELEASE_0.3.137_TESTS.md).

## OpenRF v0.3.136 — Phase 16I Emergency Medical ID

- Add an explicitly enabled, loopback-only emergency document and private selected-field editor, disable/delete controls and authenticated wallet-width print view. Disabled by default; no guest or Vault integration, no QR or native lock-screen access. See [guide](docs/FIELD_TOOLKIT.md), [validation](docs/RELEASE_0.3.136_TESTS.md).

## OpenRF v0.3.135 — Phase 16H local calendar and scheduling

- Add private UTC event, task, alarm, rotation, birthday/anniversary and countdown records; month/week/agenda views, optional active-view chime, stopwatch, limited UTC ICS exchange, dashboard preview and opt-in daily inventory reminders. Persist due times and notice markers, coalesce missed recurrences, preserve original inbox IDs and retry on full inbox. No external messages, automatic sunrise-relative alarms or native audio. See [guide](docs/FIELD_TOOLKIT.md), [validation](docs/RELEASE_0.3.135_TESTS.md).

## OpenRF v0.3.134 — Phase 16G experimental NOAA Weather Radio

- Reuse existing bounded RTL-FM capture/receiver locking for seven NOAA channels; add explicit SAME PCM analysis, two-distinct-burst confirmation, geographic code filtering, UTC validity/freshness checks, persistent deduplication and opt-in browser chime. Continuous monitoring, robust decoding, actual radio validation and forwarding remain outstanding. See [guide](docs/NOAA_WEATHER_RADIO.md), [validation](docs/RELEASE_0.3.134_TESTS.md).

## OpenRF v0.3.133 — Phase 16F private trip planning and overdue alerts

- Add local trip plans, explicit persistent arming, operator check-ins and reported location, sampled backend overdue notices with persistent deduplication and bounded inbox retry, manual contact-message preview; no automatic transport or independent monitor. Add 16M construction geometry/material takeoffs and 16N natural-building reference and mix calculators to the roadmap. See [guide](docs/FIELD_TOOLKIT.md), [validation](docs/RELEASE_0.3.133_TESTS.md).

## OpenRF v0.3.132 — Phase 16E private supply inventory

- Add persistent private supply records with quantities, custom categories, expiration and maintenance dates, notes, search and category filtering. Explicit date checks create deduplicated local inbox notices; no scheduler or remote delivery. Explicit compatible stock handoff to camping calculators. Additive main database table and compatible notification source migration. See [guide](docs/FIELD_TOOLKIT.md) and [validation](docs/RELEASE_0.3.132_TESTS.md).

## OpenRF v0.3.131 — Phase 16D local music and video

- Add browser-local Media tab, explicit file selection, ordered queue, shuffle/repeat, resume, private playlist import/export, bounded MP3 tags/artwork and navigation speech pause hook. No new API, dependency, database migration or server filesystem access. See [guide](docs/FIELD_TOOLKIT.md) and [validation](docs/RELEASE_0.3.131_TESTS.md).

## OpenRF v0.3.130 — Phase 16C camping and survival calculators

- Add a stacked, offline Camping tab with ten manual planning tools, reuse existing battery and solar calculators, clear quantities on unit changes, and bound weather estimates using NOAA/NWS equations. No live weather, data persistence, API, migration or dependency changes. See [guide](docs/FIELD_TOOLKIT.md) and [validation](docs/RELEASE_0.3.130_TESTS.md).

## OpenRF v0.3.129 — Phase 16B expanded conversion calculators

- Add an offline Conversions tab in Field Toolkit with 16 categories, explicit US customary/Imperial units, temperature validation, reversible unit selection, live results and touch-friendly controls. Preserve existing specialized calculators and session-only inputs. No API, migration or new dependency. See [guide](docs/FIELD_TOOLKIT.md) and [validation](docs/RELEASE_0.3.129_TESTS.md).

## OpenRF v0.3.128 — Phase 16A standard and scientific calculators

- Add a dedicated offline Calculator tab in Field Toolkit with a touch keypad, typed expression input, arithmetic, fractions, percentages, scientific functions and degree/radian selection. Bounded arithmetic parser, approximate numeric results and session-only previous answer; no network, persistence, API, migration or new dependency. Preserve existing specialized calculators. See [guide](docs/FIELD_TOOLKIT.md) and [validation](docs/RELEASE_0.3.128_TESTS.md).

## OpenRF v0.3.127 — Phase 15N touchscreen polish and integration checks

- Keep the sidebar open at the 1280×800 touchscreen target and all viewports above 900 CSS pixels; retain the narrow drawer. Increase selected Settings, search and map touch target sizes without changing map data or the default appearance.
- Add isolated platform layout/controller checks and a separate authenticated browser acceptance matrix. Correct the older smoke test to select System health before checking modules. Close Phase 15 initial implementation with acceptance and deferred requirements retained. See [platform plan](docs/PLATFORM_IMPROVEMENTS.md) and [validation](docs/RELEASE_0.3.127_TESTS.md).

## OpenRF v0.3.126 — Phase 15M unified offline readiness

- Expand App Settings → System health → Offline field readiness into a single explicit private snapshot covering maps, saved regions, loopback routing, terrain, reference freshness, library storage, main data capacity, battery and historical Emergency checklist confirmations.
- Report independent unavailable states, missing preparation and manual checks without field certification, GPS, RF operation, data acquisition or online requests. Clear results on exit; no persistence, migration or new dependency. See [platform plan](docs/PLATFORM_IMPROVEMENTS.md) and [validation](docs/RELEASE_0.3.126_TESTS.md).

## OpenRF v0.3.125 — Phase 15L expansion SDK

- Add experimental bounded versioned driver manifests, explicit capability states and a reviewed synthetic-only fixture with opt-in, bounded read lifecycle and cleanup.
- Extend existing authenticated hardware inventory with SDK metadata; no external plugin execution, hardware actions, guest routes or new dependencies. See [SDK guide](docs/PLUGIN_SDK.md) and [validation](docs/RELEASE_0.3.125_TESTS.md).

## OpenRF v0.3.124 — Phase 15K verified offline updates

- Optional Ed25519 detached release signature, explicit out-of-band public-key fingerprint, strict newer-version policy, and verification of exact ZIP bytes before structural validation.
- Private isolated staging with no candidate execution, extraction, live installation or updater modification. No official signing key or signature is bundled; see [offline update guide](docs/OFFLINE_RELEASE_UPDATES.md) and [validation](docs/RELEASE_0.3.124_TESTS.md).

## OpenRF v0.3.123 — Phase 15J encrypted local backup and privacy boundaries

- Optional `.orfbackup` streaming AES-256-GCM envelope for selected multi-store archives, with hidden interactive passphrase entry, authenticated frames and terminal record; no plaintext ZIP staging or silent fallback.
- Verify and recover encrypted archives through the same isolated recovery workflow; legacy ZIPs remain supported. Recovery output is plaintext and must be protected separately.
- Document privacy boundaries and permission/export review, update Storage guidance and [validation](docs/RELEASE_0.3.123_TESTS.md). Existing Emergency and Personal Vault formats are unchanged. Independent cryptographic review and native testing remain pending.

## OpenRF v0.3.122 — Phase 15I backup verification and isolated recovery

- Independently validate Phase 15H ZIP inventory, permitted paths, sizes, CRC and SHA-256 without writing live data.
- Recover to a reviewed new private directory only, with space checks, SQLite quick checks, cleanup on failure and a completion receipt. No automatic live replacement, authentication or new encryption.
- Update Storage guidance and [validation](docs/RELEASE_0.3.122_TESTS.md); existing Emergency and Vault recovery unchanged.

## OpenRF v0.3.121 — Phase 15H local backup creation

- Add explicit stopped-app backup preview and creation of selected known data stores with per-file SHA-256, capacity preflight, no-overwrite publication and private permissions.
- Preserve existing encrypted emergency and Vault backups; no new restore or encryption workflow. Add approved Phases 16–21 and deferred work to the master roadmap.
- See [validation](docs/RELEASE_0.3.121_TESTS.md).

## OpenRF v0.3.120 — Phase 15G storage management

- Add bounded local storage inventory and distinct filesystem capacity readings in the Storage tab.
- Preview and explicitly remove only verified disposable FCC coverage overview caches; preserve source data and records.
- See [validation](docs/RELEASE_0.3.120_TESTS.md).

## OpenRF v0.3.119 — Phase 15F system self-test and Settings organization

- Group App Settings into eight accessible tabs with consistent, theme-aware form styling and retained controls.
- Add explicit local system snapshot with sanitized JSON export, evidence-limited states and cancellation; reuse existing private read-only endpoints.
- Preserve Classic appearance outside Settings; no new backend dependencies or migrations. See [validation](docs/RELEASE_0.3.119_TESTS.md).

## OpenRF v0.3.118 — Phase 15E optional field appearance

- App Settings appearance selector: original Classic by default, optional Daylight, High Contrast and Night Vision. Browser-local preferences, scoped color overrides and independent map basemaps. No changes to original CSS files or hardware brightness. See [platform plan](docs/PLATFORM_IMPROVEMENTS.md) and [validation](docs/RELEASE_0.3.118_TESTS.md).

## OpenRF v0.3.117 — Phase 15D customizable Overview

- Browser-local layout with five stable widget sections, explicit reorder/hide/reset, configurable workspace shortcuts and independent saved-total availability. Retains existing demo and export controls. See [platform plan](docs/PLATFORM_IMPROVEMENTS.md) and [validation](docs/RELEASE_0.3.117_TESTS.md).

## OpenRF v0.3.116 — Phase 15C saved-record search

- Explicit local metadata search for journal entries, investigations and observations, scoped and bounded; no indexing or automatic actions. See [platform plan](docs/PLATFORM_IMPROVEMENTS.md) and [validation](docs/RELEASE_0.3.116_TESTS.md).

## OpenRF v0.3.115 — Phase 15B offline feature search

- Local, keyboard/touch accessible feature directory with ranked matches and workspace hints; routes through the existing shell and does not search saved records or execute commands. See [platform plan](docs/PLATFORM_IMPROVEMENTS.md) and [validation](docs/RELEASE_0.3.115_TESTS.md).

## OpenRF v0.3.114 — Phase 15A platform audit and roadmap

- Audit existing search, dashboard, theme, readiness, backup, privacy, storage, update and optional-driver foundations. Establish ordered 15A–15N implementation batches and acceptance gates; no new runtime behavior or schema changes. See [platform plan](docs/PLATFORM_IMPROVEMENTS.md) and [validation](docs/RELEASE_0.3.114_TESTS.md).

## OpenRF v0.3.113 — Phase 14N and responsive Map Layers

- Wider, map-contained Layers sheet with category jumps and adaptive quick-layer grid; preserves existing controls, sidebar and other map popups. Added cross-domain animal tracking regression and a [physical acceptance register](docs/ANIMAL_TRACKING_ACCEPTANCE.md). Initial Phase 14 implementation sequence closed, not physical validation. See [validation](docs/RELEASE_0.3.113_TESTS.md).

## OpenRF v0.3.112 — Phase 14M selective RoamRF exchange and sidebar fixes

- Preview-first, all-or-nothing v5 profile and safe-zone import, duplicate refusal and local compatible metadata export. No retained-fix ingestion, automatic sync or Android file transfer. Fixed Vehicle Diagnostics page registration and replaced both tracking and vehicle icons with theme-colored SVGs. See [integration](docs/ROAMRF_INTEGRATION.md) and [validation](docs/RELEASE_0.3.112_TESTS.md).

## OpenRF v0.3.111 — Phase 14L private cellular relay pull

- Experimental manually authorized latest-fix polling from the separately operated RoamRF private relay, with distinct UUID assignment scope, pinned TLS, poll-only key, stale and duplicate protection, and stored-relay map provenance. No cellular modem, automatic polling, upload acknowledgments or relay deployment in OpenRF. See [integration](docs/ROAMRF_INTEGRATION.md) and [validation](docs/RELEASE_0.3.111_TESTS.md).

## OpenRF v0.3.110 — Phase 14K direct Wi-Fi collar pull

- Experimental manually authorized private IPv4 pinned-TLS RRP1/RRF1 poll, UUID assignments, persistent bounded replay ledger and GPS ingestion into the existing map. Untimed battery values are not stored as fresh telemetry; no persistent credentials, background polls or verified collar firmware. See [integration](docs/ROAMRF_INTEGRATION.md) and [validation](docs/RELEASE_0.3.110_TESTS.md).

## OpenRF v0.3.109 — Phase 14J private gateway exchange

- Prepare and verify peer-bound HMAC-authenticated local GPS reports; import into explicitly assigned gateway scopes, preserving original timestamps. Manual transport only; no network listener, automatic forwarding or identity guarantee. See [integration](docs/ROAMRF_INTEGRATION.md) and [validation](docs/RELEASE_0.3.109_TESTS.md).

## OpenRF v0.3.108 — Phase 14I experimental direct USB collar configuration

- Read connected enrolled collar position interval, authorize one bounded write and compare reconnect snapshot; no remote commands or verified hardware claim. See [integration](docs/ROAMRF_INTEGRATION.md) and [validation](docs/RELEASE_0.3.108_TESTS.md).

## OpenRF v0.3.107 — Phase 14H lost animal recovery

- Add explicit recovery actions on the existing map, freshly retrieved eligible collar coordinates, recent measured device-fix distance and true bearing, and confirmation-gated fixed navigation target preparation. No moving-target guidance or automatic GPS request. See [integration](docs/ROAMRF_INTEGRATION.md) and [validation](docs/RELEASE_0.3.107_TESTS.md).

## OpenRF v0.3.106 — Phase 14G local animal tracking notifications

- Add explicit per-launch monitoring for sampled safe-zone transitions and report gaps, bounded deduplication, and private inbox provenance. No direct-contact verification, external delivery or containment guarantee. See [integration](docs/ROAMRF_INTEGRATION.md) and [validation](docs/RELEASE_0.3.106_TESTS.md).

## OpenRF v0.3.105 — Phase 14F private animal safe zones

- Add revision-checked circular and polygon safe zones, shared animal membership, map-center editing and optional overlays on the existing map. No alerts or physical fence control. See [integration](docs/ROAMRF_INTEGRATION.md) and [validation](docs/RELEASE_0.3.105_TESTS.md).

## OpenRF v0.3.104 — Phase 14E private animal location history

- Add opt-in bounded GPS history, explicit retention and deletion, historical review and local JSON export. Preserve assignment provenance and withhold conflicting fixes. Show optional historical dots and dashed movement segments on the existing map. See [integration](docs/ROAMRF_INTEGRATION.md) and [validation](docs/RELEASE_0.3.104_TESTS.md).

## OpenRF v0.3.103 — Phase 14D shared Animal Tracking map layer

- Add opt-in named animal markers to the existing vector and raster map with local refresh, filtering, stale fix labels and private cleanup. No separate map or automatic pan.
- Add scoped latest battery telemetry with independent measurement timestamps and conflict handling; no history, safe zones or alerts yet. See [integration](docs/ROAMRF_INTEGRATION.md) and [validation](docs/RELEASE_0.3.103_TESTS.md).

## OpenRF v0.3.102 — Phase 14C received collar positions

- Extend the existing Meshtastic serial receiver for enrolled collar reports with GPS timestamp validation, generation checks, receiver scope, persistent last-known deduplication and conflict handling. No second connection or cache import.
- Show receiver scope and snapshot freshness in Animal Tracking; no separate map, continuous history or alerts. See [integration plan](docs/ROAMRF_INTEGRATION.md) and [validation](docs/RELEASE_0.3.102_TESTS.md).

## OpenRF v0.3.101 — Phase 14B animal profiles and collar assignments

- Add private Animal Tracking management workspace, revision-checked profiles and scoped collar assignment records with local search. No radio I/O, tracking positions or separate map. See [integration plan](docs/ROAMRF_INTEGRATION.md) and [validation](docs/RELEASE_0.3.101_TESTS.md).

## OpenRF v0.3.100 — Phase 14A native animal tracking architecture

- Review RoamRF v0.1.25 and existing mesh, map, history and notification foundations. Adopt independent Linux module with shared collar interoperability, not an Android port.
- Establish existing-map Animal Tracking layer, freshness/provenance, private storage and transport gates in [Phase 14A–14N plan](docs/ROAMRF_INTEGRATION.md). No new runtime, dependencies, schema or copied Android source. Next 14B profiles and assignments. See [validation](docs/RELEASE_0.3.100_TESTS.md).

## OpenRF v0.3.99 — Phase 13J integration validation and hardware readiness

- Correct USB cleanup so a failed terminal settings restoration does not skip release of terminal exclusivity.
- Exercise authenticated USB scans through a simulated Linux serial terminal to local historical reports, including failed protocol close, mutex release and database reopen. Add [hardware acceptance and remaining feature register](docs/VEHICLE_HARDWARE_ACCEPTANCE.md). No new dependencies, schema changes or physical test claims.
- Close the initial Phase 13 implementation sequence with explicit outstanding capabilities and validation gates; see [validation](docs/RELEASE_0.3.99_TESTS.md).

## OpenRF v0.3.98 — Phase 13I initial wireless OBD-II adapter probes

- Explicit one-shot read-only probes over configured Bluetooth Classic RFCOMM or private IPv4 TCP; existing BlueZ pairing required for Bluetooth. No client-supplied destinations, discovery, pairing, arbitrary commands, or automatic retry. Shared diagnostic mutex and bounded socket exchange; no verified adapter or vehicle identity.
- Dedicated wireless probe panel; all existing USB scans and recording features retained. Wireless scans, BLE, physical testing and encryption verification remain deferred. See [integration plan](docs/OPENAUTODIAG_INTEGRATION.md) and [validation](docs/RELEASE_0.3.98_TESTS.md).

## OpenRF v0.3.97 — Phase 13H initial offline references and Android garage backup compatibility

- Eight original offline diagnostic reference topics, searchable in Vehicle Diagnostics; no bundled factory manuals or torque values.
- Inspect an OpenAutoDiag v1 ZIP (4 MiB compressed limit) and explicitly merge basic garage profiles only. Transactional, no overwrite, duplicate source-ID tombstones; ignored attachments and scans are not restored or validated as readings. No VIN, mileage, engine or notes imported. No Android source or protected resources copied.
- See [integration details](docs/OPENAUTODIAG_INTEGRATION.md) and [validation](docs/RELEASE_0.3.97_TESTS.md). Full repair document/torque library and backup restoration remain deferred.

## OpenRF v0.3.96 — Phase 13G initial diagnostic recordings and reports

- Opt-in archive of completed USB diagnostic results with original timestamps and outcomes, bounded local retention, historical review and JSON report export. No timed playback, continuous recording or verified vehicle association. See [validation](docs/RELEASE_0.3.96_TESTS.md).

## OpenRF v0.3.95 — Phase 13F initial current-sensor sampling

- Extend the existing read-only USB scan with a fixed allowlist for all 16 numeric Mode 01 PIDs. Three requests per explicitly confirmed batch, with at least one second between requests and existing serial ownership, protocol checks and deadlines.
- Add a current-sensor selector, timestamped reply list and independent-point plot of completed samples. Preserve zero, missing and multiple replies; never merge unknown ECU identities. ECU supply voltage is not direct battery voltage. No continuous stream, persistent recording or new schema/dependency. See [integration plan](docs/OPENAUTODIAG_INTEGRATION.md) and [validation](docs/RELEASE_0.3.95_TESTS.md).

## OpenRF v0.3.94 — Phase 13E initial engine diagnostics

- Repair the inherited shell source-fingerprint regression for the v0.3.93 vehicle page title; full JavaScript suite passes.
- Extend the existing USB transport with fixed read-only DTC, readiness and limited freeze-frame scans; named readiness flags, separate reply outcomes, timestamps, manual protocol confirmation after each query, no code clearing or arbitrary commands.
- Add scan controls and readable transient results to Vehicle Diagnostics. Preserve unverified vehicle/ECU identity, skip unavailable freeze measurements and legacy permanent DTC requests, retain existing garage and connection probe. VIN, multi-frame handling, persistence and physical validation remain pending. See [integration plan](docs/OPENAUTODIAG_INTEGRATION.md) and [validation](docs/RELEASE_0.3.94_TESTS.md).

## OpenRF v0.3.93 — Phase 13D vehicle garage and UI

- Add a dedicated Vehicle Diagnostics sidebar workspace with local operator-entered vehicle profiles, revision-checked edits and removal, and the existing one-shot USB connection probe.
- No automatic vehicle identity or scan association, no code clearing, no Android code reuse. See [integration plan](docs/OPENAUTODIAG_INTEGRATION.md) and [validation](docs/RELEASE_0.3.93_TESTS.md).

## OpenRF v0.3.92 — Phase 13C Linux USB adapter foundation

- Add an opt-in ELM327-compatible USB serial probe with explicit baud and protocol selection, bounded prompt exchange, shared serial ownership and local exclusive access, and a fixed Mode 01 PID 00 request. Separate adapter acknowledgement from parsed ECU response; no verified identity, background polling, raw commands or clearing.
- Close the adapter protocol after a completed probe, restore serial attributes, and do not retry on failure. Physical adapter compatibility, HTTP cancellation, full scan, multi-frame handling and UI remain pending.
- See [integration plan](docs/OPENAUTODIAG_INTEGRATION.md) and [validation](docs/RELEASE_0.3.92_TESTS.md).

## OpenRF v0.3.91 — Phase 13B native OBD-II protocol foundation

- Add independent, standard-library-only read-only OBD-II request allowlist and typed payload parser for 16 numeric PIDs, support bitmaps, readiness bits, freeze frame zero and stored/pending/permanent trouble codes.
- Require explicit CAN counted or legacy paired DTC framing; preserve individual responses, valid empty results, missing data and errors without guessing transport formats.
- No vehicle connection, API, UI, raw command execution or code clearing. See [integration plan](docs/OPENAUTODIAG_INTEGRATION.md) and [validation](docs/RELEASE_0.3.91_TESTS.md).

## OpenRF v0.3.90 — CI stabilization before Phase 13B

- Register the existing hardware validation script in the ordered frontend contract; preserve the static resource allowlist.
- Scope the shared preflight assertion to the core CI job and retain explicit focused optional-job coverage. Synchronize the optional dependency contract with the vault and SGP4 extras.
- No new vehicle functionality or runtime dependencies. See [validation](docs/RELEASE_0.3.90_TESTS.md).

## OpenRF v0.3.89 — Phase 13A OpenAutoDiag integration design

- Review supplied OpenAutoDiag v0.31.8 Android source and map existing diagnostic, storage, recording and offline reference features to a native Linux integration.
- Document the licensing gate, read-only vehicle safety boundaries and phased acceptance plan; no Android code or runtime integration included.
- Move platform improvements after OpenAutoDiag and RoamRF; preserve all outstanding Phase 12 work.
- See [integration plan](docs/OPENAUTODIAG_INTEGRATION.md) and [validation record](docs/RELEASE_0.3.89_TESTS.md).

## OpenRF v0.3.88 — Phase 12N hardware validation register

- Add 14 fixed local hardware validation checks with evidence references, revision protection and explicit operator-reported outcomes. No automatic verification, calibration correction, safety certification or control authorization.
- Track remaining physical implementation and validation separately from completion of the initial Phase 12 software batches.
- [Release validation](docs/RELEASE_0.3.88_TESTS.md).

## OpenRF v0.3.87 — Phase 12M custom remote layouts

- Add persistent, revision-checked local remote layout preferences with profile search, custom labels, action order, visibility and inert previews. Layout edits preserve existing learned bindings; underlying profile edits clear layout preferences. No operational custom controls or arbitrary commands. See [validation](docs/RELEASE_0.3.87_TESTS.md).

## OpenRF v0.3.86 — Phase 12L external controllers

- Add an experimental HMAC-authenticated USB bridge for configured low-voltage indicators (status/on/off), with ESP32, LoRa and wired transport choices, fresh challenge nonces, per-operation consent, no saved key or automatic retry. Downstream adapters and physical validation pending. See [validation](docs/RELEASE_0.3.86_TESTS.md).

## OpenRF v0.3.85 — Phase 12K smart-home integration

- Reuse bounded authorized lamp bridge operations for smart-home profiles, with isolated Zigbee, Z-Wave, Matter and Home Assistant transport choices, separate handshake and no native device adapters yet. See [validation](docs/RELEASE_0.3.85_TESTS.md).

## OpenRF v0.3.84 — Phase 12J local wireless controls

- Add explicit single-operation status/on/off for authorized consumer lamps using a candidate configured USB Wi-Fi/BLE bridge, with exact device identity checks, profile revision validation and no retries. Firmware and native adapters pending. See [validation](docs/RELEASE_0.3.84_TESTS.md).

## OpenRF v0.3.83 — Phase 12I garage/gate status

- Add explicit read-only garage/gate status snapshots tied to selected profiles; no motion or safety certification. See [hardware guide](docs/HARDWARE_EXPANSION.md) and [validation](docs/RELEASE_0.3.83_TESTS.md).

## OpenRF v0.3.82 — Phase 12H sub-GHz enrollment

- Add explicit, read-only controller-reported enrollment receipts for authorized non-access consumer profiles. Bounded USB protocol, duplicate and revision checks, local forget, no RF transmission or pairing command. Physical controller firmware and manufacturer interoperability pending. See [Phase 12 guide](docs/HARDWARE_EXPANSION.md) and [validation](docs/RELEASE_0.3.82_TESTS.md).

## OpenRF v0.3.81 — Phase 12G infrared learning

- Add explicit NEC consumer IR learning, local button bindings, forget and single-send through a candidate USB bridge. Per-operation consent, profile revision and binding token validation, shared USB guard and no automatic retry. Physical bridge firmware and appliance validation pending. See [validation](docs/RELEASE_0.3.81_TESTS.md).

## OpenRF v0.3.80 — Phase 12F universal remote profiles

- Add private, durable, bounded unpaired device profiles with six semantic templates, explicit local change consent and revision-checked edit/delete. No pairing or device control. Repair inherited missing static-resource and script-order registrations for the thermal, hazard and power panels. See [Phase 12 guide](docs/HARDWARE_EXPANSION.md) and [validation](docs/RELEASE_0.3.80_TESTS.md).

## OpenRF v0.3.79 — Phase 12E power telemetry

- Add authorized one-shot Power Serial v1 bridge and historical preview, separate USB/solar input and USB output metrics, battery energy and temperature, planning reserve and constant-rate estimates. No physical power control, reserve enforcement or automatic shutdown. See [Phase 12 guide](docs/HARDWARE_EXPANSION.md) and [validation](docs/RELEASE_0.3.79_TESTS.md).

## OpenRF v0.3.78 — Phase 12D lightning and radiation snapshots

- Add experimental, explicitly authorized USB lightning/radiation snapshots and historical JSON preview; distinguish events, noise, missing data, counts and detector-reported dose. No safety alarm, verified hardware, continuous monitoring or dose conversion. See [Phase 12 guide](docs/HARDWARE_EXPANSION.md) and [validation](docs/RELEASE_0.3.78_TESTS.md).

- Record protected USB power output / power-bank operation as a Phase 12E requirement alongside USB-C and solar input; hardware and control implementation pending.

## OpenRF v0.3.77 — Phase 12C thermal frame software

- Add bounded authorized one-shot USB thermal frame protocol and historical JSON viewer, native heatmap, grayscale, temperature statistics and pixel inspection. No live stream, native firmware or calibration claim. See [Phase 12 guide](docs/HARDWARE_EXPANSION.md) and [validation](docs/RELEASE_0.3.77_TESTS.md).

## OpenRF v0.3.76 — Phase 12B environmental sensors

- Extend weather USB bridge and local archive with nullable PM2.5, PM10 and measured CO₂; add pressure and air-quality dashboard, manual entry, history and CSV. Preserve peer sensor v1, excluding extended records. No native air-quality firmware validation or AQI. Record USB/solar and RoamRF roadmap additions. See [Phase 12 guide](docs/HARDWARE_EXPANSION.md) and [validation](docs/RELEASE_0.3.76_TESTS.md).

## OpenRF v0.3.75 — Phase 12A expansion driver inventory

- Add a typed built-in driver descriptor registry and metadata-only expansion inventory to the existing hardware manager, distinguishing existing weather adapter code, visible prerequisites and planned hardware. No dynamic plugin loading, new device I/O, control or trust. See [Phase 12 guide](docs/HARDWARE_EXPANSION.md) and [validation](docs/RELEASE_0.3.75_TESTS.md).

## OpenRF v0.3.74 — Phase 11H ecosystem replay hardening

- Make explicit manual text verification consume a sender/nonce record transactionally. Reject repeat verification across restart and re-enrollment; cap at 4096 entries with no automatic eviction. Diagnostics reports aggregate usage. No message or key storage, freshness claim, permanent trust, or network transport. See [Phase 11 guide](docs/DEVICE_ECOSYSTEM.md) and [validation](docs/RELEASE_0.3.74_TESTS.md).

## OpenRF v0.3.73 — Phase 11G local ecosystem diagnostics

- Add an explicit private read-only snapshot of local identity, capabilities, enrolled peer claims and bounded journal/sensor import history counts, including unenrolled senders. Connection unknown; no remote probe, trust grant, content export or new transport. See [Phase 11 guide](docs/DEVICE_ECOSYSTEM.md) and [validation](docs/RELEASE_0.3.73_TESTS.md).

## OpenRF v0.3.72 — Phase 11F historical sensor report exchange

- Add manual authenticated exchange of selected saved receiver-reported weather samples, explicit preview/archive and bounded duplicate refusal. Separate historical peer archive, no sensor identifiers, live ingestion, hardware access, automated alerts or transport. See [Phase 11 guide](docs/DEVICE_ECOSYSTEM.md) and [validation](docs/RELEASE_0.3.72_TESTS.md).

## OpenRF v0.3.71 — Phase 11E selective journal text exchange

- Add manually exchanged pair-key authenticated journal text envelopes, explicit preview/import, one-copy-per-source duplicate protection and an additive import ledger. Only title, note and category are exported; no location metadata, tags, links or attachments. No remote transport, trust grant, encryption or revision merge. See [Phase 11 guide](docs/DEVICE_ECOSYSTEM.md) and [validation](docs/RELEASE_0.3.71_TESTS.md).

## OpenRF v0.3.70 — Phase 11D Pocket LXMF interoperability workflow

- Add an explicit Pocket-oriented LXMF address review and conversation handoff in Reticulum Inbox, including bounded loaded message evidence by address and safeguards for unsent drafts and attachments. No automatic send, pairing, contact save or new network service. Physical Pocket interoperability remains unverified. See [Phase 11 guide](docs/DEVICE_ECOSYSTEM.md) and [validation](docs/RELEASE_0.3.70_TESTS.md).

## OpenRF v0.3.69 — Phase 11C manual authenticated peer text

- Add experimental offline pair-key HMAC text envelopes bound to enrolled sender/recipient IDs with explicit prepare/verify, bounded UTF-8 text and no trust grant. No encryption, replay prevention, key persistence, delivery tracking or transport. See [Phase 11 guide](docs/DEVICE_ECOSYSTEM.md) and [validation](docs/RELEASE_0.3.69_TESTS.md).

## OpenRF v0.3.68 — Phase 11B manual device card exchange

- Add explicit offline exchange of unsigned installation cards and a bounded unverified peer registry, with duplicate/self-ID rejection, removal and no permissions. No discovery broadcasts, authenticated pairing or peer transport. Additive peer table and private GET/POST API. See [Phase 11 guide](docs/DEVICE_ECOSYSTEM.md) and [validation](docs/RELEASE_0.3.68_TESTS.md).

## OpenRF v0.3.67 — Phase 11A local device identity foundation

- Add an opt-in, private installation UUID, display name and intended role under App settings. Local software capability scope is distinct from verified hardware, trust or connectivity; no network advertising, pairing or sharing. Additive singleton table and private GET/POST API. Correct a pre-existing stale library route-count assertion without changing production library behavior. See [Phase 11 guide](docs/DEVICE_ECOSYSTEM.md) and [validation](docs/RELEASE_0.3.67_TESTS.md).

## OpenRF v0.3.66 — Phase 10I satellite service planning

- Add an offline USD cost scenario with operator-entered fixed and per-attempt charges, planned and additional attempts, budget comparison and readiness checklist. No live modem, provider pricing, spending enforcement or send authorization. See [Phase 10 guide](docs/SATELLITE_DIGITAL_RADIO.md) and [validation](docs/RELEASE_0.3.66_TESTS.md).

## OpenRF v0.3.65 — Phase 10H manual LXMF gateway handoff

- Add explicitly authorized review of bounded, signature-validated received LXMF text within the satellite profile limit; copy one selected message into an empty unsaved satellite draft. No automatic queue, pairing, verified Pocket identity, live forwarding or service traffic. See [Phase 10 guide](docs/SATELLITE_DIGITAL_RADIO.md) and [validation](docs/RELEASE_0.3.65_TESTS.md).

## OpenRF v0.3.64 — Phase 10G satellite check-in preview

- Add one-time local gpsd or manual-coordinate preview, UTC source labeling, reported accuracy, stale-fix rejection and separate copy into an unsent draft. No tracking, automatic queueing, provider access, transmission or monitored SOS. See [Phase 10 guide](docs/SATELLITE_DIGITAL_RADIO.md) and [validation](docs/RELEASE_0.3.64_TESTS.md).

## OpenRF v0.3.63 — Phase 10F local satellite outbox

- Add a private bounded SQLite outbox for explicitly confirmed non-sensitive local drafts, UTF-8 byte checks, cancellation and deletion of canceled drafts. States never indicate transmission or delivery. No auto-send, recipient, service, receive queue or delivery receipt integration. See [Phase 10 guide](docs/SATELLITE_DIGITAL_RADIO.md) and [validation](docs/RELEASE_0.3.63_TESTS.md).

## OpenRF v0.3.62 — Phase 10E satellite text codec foundation

- Add a candidate RockBLOCK 9602/9603 SBD offline UTF-8 outgoing buffer and incoming test-frame codec with directional byte limits and checksum checks, an explicit test-only private preview and readiness status. No modem I/O, provider access, queue, delivery confirmation or charges. See [Phase 10 guide](docs/SATELLITE_DIGITAL_RADIO.md) and [validation](docs/RELEASE_0.3.62_TESTS.md).

## OpenRF v0.3.61 — Phase 10D historical digital telemetry

- Add explicit authorized historical rtl_433 weather JSON-lines preview, Celsius normalization, relative humidity, per-line rejection and passive executable discovery. No raw RF decoding, capture, sensor tracking, persistence or alerts; live reception and additional protocols remain pending. Existing APRS unchanged. See [Phase 10 guide](docs/SATELLITE_DIGITAL_RADIO.md) and [validation](docs/RELEASE_0.3.61_TESTS.md).

## OpenRF v0.3.60 — Phase 10C sampled satellite passes

- Add bounded private offline geometric pass sampling from operator-provided TLE, UTC start and WGS84 observer coordinates, with 30-second samples, threshold windows, sampled peak, azimuth and range. No exact rise/set, terrain, optical visibility, RF coverage, location persistence or alerts. Real SGP4 integration validation remains pending; geometry and mocked scheduling tests run locally. See [Phase 10 guide](docs/SATELLITE_DIGITAL_RADIO.md) and [validation](docs/RELEASE_0.3.60_TESTS.md).

## OpenRF v0.3.59 — Phase 10B experimental offline orbital prediction

- Add manual TLE position calculation with optional SGP4, epoch bounds and modeled TEME/geocentric output. No catalog persistence or live tracking; actual engine reference pending. See [Phase 10 guide](docs/SATELLITE_DIGITAL_RADIO.md) and [validation](docs/RELEASE_0.3.59_TESTS.md).

## OpenRF v0.3.58 — Phase 10A satellite and digital radio readiness

- Add explicit passive Linux serial endpoint inspection and a stable planned capability registry under Hardware → Radios & Networks. No modem probing, decoder, service connection or transmission; no new dependency or persistent data. See [Phase 10](docs/SATELLITE_DIGITAL_RADIO.md) and [validation](docs/RELEASE_0.3.58_TESTS.md).

## OpenRF v0.3.57 — Phase 9E vault input hardening and adversarial tests

- Reject duplicate JSON keys, nonstandard constants and non-UTF-8 input on vault requests and authenticated payloads; reject malformed action types explicitly. Discard late verification status after concealment and reduce input spellcheck exposure. Exercise near-capacity HTTP restore and backup, malformed data and filesystem hazards. Scoped software phase complete; independent review and native/browser acceptance gates remain open. See [vault guide](docs/PERSONAL_VAULT.md) and [validation](docs/RELEASE_0.3.57_TESTS.md).

## OpenRF v0.3.56 — Phase 9D encrypted vault recovery

- Add authenticated encrypted backup download, validated no-overwrite restore to a missing vault, and atomic passphrase rotation; all end verification. Old backups retain original passphrases. No forgotten-passphrase reset, secure erasure, or production assurance. See [vault guide](docs/PERSONAL_VAULT.md) and [validation](docs/RELEASE_0.3.56_TESTS.md).

## OpenRF v0.3.55 — Phase 9C experimental encrypted personal records

- Add bounded encrypted notes, personal records and opaque small documents, authenticated list/read/add/replace/delete, per-operation passphrase verification and cooldown, permission-restricted atomic ciphertext replacement and advisory cross-process locking. Prior empty containers remain readable. No recovery, secure deletion or production security assurance; disposable test data only. See [vault guide](docs/PERSONAL_VAULT.md) and [validation](docs/RELEASE_0.3.55_TESTS.md).

## OpenRF v0.3.54 — Phase 9B encrypted empty-vault storage and locking

- Add create-only owner-restricted encrypted empty container beside the private database, authenticated loopback setup/verify/lock controls, fixed five-minute verification, five-second attempt cooldown and serialized cryptographic work. No plaintext fallback, retained key, content API, passphrase change or recovery. See [vault guide](docs/PERSONAL_VAULT.md) and [validation](docs/RELEASE_0.3.54_TESTS.md).

## OpenRF v0.3.53 — Phase 9A vault cryptographic foundation

- Add bounded internal authenticated encryption envelope using optional `cryptography` AES-256-GCM and domain-separated PBKDF2-HMAC-SHA256; document threat model and future storage/session boundaries. Add optional-backend CI tests. No vault storage, routes, unlock controls or sensitive-data ingestion. See [vault guide](docs/PERSONAL_VAULT.md) and [validation](docs/RELEASE_0.3.53_TESTS.md).

## OpenRF v0.3.52 — Phase 8F scheduled check history

- Add bounded private history of completed scheduled storage checks, with original thresholds, intervals, warning authorization and delivery outcomes. Atomic history/result/delivery writes, newest 128 entries retained, no canceled or rolled-back results. Expandable history view, no new live adapters or actions. See [Phase 8 guide](docs/AUTOMATION.md) and [validation](docs/RELEASE_0.3.52_TESTS.md).

## OpenRF v0.3.51 — Phase 8E scheduled storage notification safety

- Add explicit per-launch opt-in for automatic private storage warnings. Persistent low-episode suppression, 15-minute monotonic cooldown, bounded inbox and atomic result/delivery. Preserve old inbox IDs, acknowledgment and sequence during source-constraint migration. No other live rules or hardware actions. See [Phase 8 guide](docs/AUTOMATION.md) and [validation](docs/RELEASE_0.3.51_TESTS.md).

## OpenRF v0.3.50 — Phase 8D scheduled local storage checks

- Add one persistent, explicitly armed filesystem-capacity schedule (60–3600 seconds) with latest UTC result, inclusive threshold, pause and deletion. Authorization is process-local; no restart catch-up, automatic notifications or hardware actions. See [Phase 8 guide](docs/AUTOMATION.md) and [validation](docs/RELEASE_0.3.50_TESTS.md).

## OpenRF v0.3.49 — Phase 8C private local notification inbox

- Add explicit operator notices and separately labeled simulated rule delivery tests with severity, UTC timestamps, acknowledgment and acknowledged-only deletion. Bounded private SQLite storage; no live rule execution, automatic delivery or hardware actions. See [Phase 8 guide](docs/AUTOMATION.md) and [validation](docs/RELEASE_0.3.49_TESTS.md).

## OpenRF v0.3.48 — Phase 8B typed automation thresholds

- Add optional inclusive battery-charge and available-storage percentage conditions, simulated values and explicit matched/not matched/unknown states. Editing a condition disables the rule for preview until explicitly enabled again. Existing rules retain event-only matching. No live readings or actions. See [Phase 8 guide](docs/AUTOMATION.md) and [validation](docs/RELEASE_0.3.48_TESTS.md).

## OpenRF v0.3.47 — Phase 8A automation rule foundation

- Add private bounded SQLite rule definitions, disabled by default, with explicit enable/disable/delete and side-effect-free synthetic event matching in App settings. Proposed notification text only; no live triggers, notification delivery, scheduler or hardware actions. See [Phase 8 guide](docs/AUTOMATION.md) and [validation](docs/RELEASE_0.3.47_TESTS.md).

## OpenRF v0.3.46 — Phase 7J relay power planning foundation

- Extend Field Toolkit Power with continuous and active relay loads, no-sun battery reserve, daily solar balance, and illustrative break-even requirements. Add Hardware guidance and native deployment acceptance checklist. No telemetry, network changes, charging or shutdown control. See [Phase 7 guide](docs/OFF_GRID_NETWORKING.md) and [validation](docs/RELEASE_0.3.46_TESTS.md).

## OpenRF v0.3.45 — Phase 7I selective peer file exchange foundation

- Export explicitly selected library filenames, sizes and bounded SHA-256 digests; compare manually exchanged manifests with a scanned peer library without changing content or metadata. Missing, conflicting, unavailable and unchecked entries are distinct. No automatic peer connection, transfer, or overwrite. See [Phase 7 guide](docs/OFF_GRID_NETWORKING.md) and [validation](docs/RELEASE_0.3.45_TESTS.md).

## OpenRF v0.3.44 — Phase 7H HaLow backhaul inspection foundation

- Integrate bounded local HaLow station association, carrier, IPv6 link-local hints and distinct-PHY gateway candidate counts in the field-network planner. No radio activation, network forwarding, routing or peer verification. Reject malformed association output and leading-option interface names. See [Phase 7 guide](docs/OFF_GRID_NETWORKING.md) and [validation](docs/RELEASE_0.3.44_TESTS.md).

## OpenRF v0.3.43 — Phase 7G passive mesh inspection foundation

- Add an ordinary Wi-Fi 802.11s role to the existing field-network planner. Inspect configured mesh-point roles and aggregate established peer-link counts only on explicit local inspection; do not expose peer identifiers or raw output.
- Distinguish missing, partial, empty and unavailable peer reports. No mesh activation, forwarding, route redundancy or failover verification. See [Phase 7 guide](docs/OFF_GRID_NETWORKING.md) and [validation](docs/RELEASE_0.3.43_TESTS.md).

## OpenRF v0.3.42 — Phase 7F relay compatibility foundation

- Report distinct Linux PHY AP/station candidates for ordinary Wi-Fi relays and HaLow gateways. Inspect configured roles only on explicit request; no forwarding, association, credentials or external requests. Same-PHY combinations are not treated as two-radio gateways.
- Extend the existing planner with a Wi-Fi relay mode and separate configured-role versus connectivity warnings. See [Phase 7 guide](docs/OFF_GRID_NETWORKING.md) and [validation](docs/RELEASE_0.3.42_TESTS.md). Native external repeater and forwarding validation deferred.

## OpenRF v0.3.41 — Phase 7E shared guest permissions and moderation

- Host can start an HTTPS announcement-only board, enable or pause all guest posts, change the notice, remove individual messages or clear the board without ending file sharing.
- Authenticated private management route requires explicit confirmation and a matching board-session identifier. Existing guest credentials do not confer moderation authority; paused posting is enforced server-side, including stale guest forms. Existing API callers that enable the board without specifying posting permission retain prior behavior.
- See [Phase 7 guide](docs/OFF_GRID_NETWORKING.md) and [validation](docs/RELEASE_0.3.41_TESTS.md). Individual guest accounts and revocation remain deferred.

## OpenRF v0.3.40 — Phase 7D local bulletin board and shared messaging

- Optional HTTPS-only session board with a frozen host notice and bounded guest posts; shared credentials do not identify individual guests. No emergency dispatch, private messaging, persistent archive or mesh relay.
- Strict origin and per-session form token, bounded body, rate/capacity limits, escaped plain text and expiry checks. Default file sharing remains read-only; private management routes remain inaccessible.
- See [Phase 7 guide](docs/OFF_GRID_NETWORKING.md) and [validation](docs/RELEASE_0.3.40_TESTS.md).

## OpenRF v0.3.39 — Phase 7C selected map and file transfers

- Extend the dedicated Survival Library inventory/import to MBTiles, PMTiles, GPX, GeoJSON, CSV, ZIP and JPEG/PNG download-only files. Add format filters and a separate map group in the guest portal.
- Retain explicit selection, revision/descriptor checks, session authentication, expiration, bounded range downloads and attachment-only handling. No live tile service, private map-store access, archive extraction or automatic sharing. Review complete file contents and redistribution rights before selecting.
- See [Phase 7 guide](docs/OFF_GRID_NETWORKING.md) and [validation](docs/RELEASE_0.3.39_TESTS.md).

## OpenRF v0.3.38 — Phase 7B browser-based offline information portal

- Reuse the existing authenticated, temporary, read-only Survival Library guest server. Group selected content into reading, archive and media sections, with local navigation, session time and transport warnings.
- Keep file selection indices, download and preview routes, authorization and native Kiwix policy unchanged; recheck session validity before returning the page. No external resources or scripts. Maps, bulletin board and messaging remain future work.
- See [Phase 7 guide](docs/OFF_GRID_NETWORKING.md) and [validation](docs/RELEASE_0.3.38_TESTS.md).

## OpenRF v0.3.37 — Phase 7A Local Wi-Fi hotspot readiness and recovery

- Reuse the existing explicit WPA2 NetworkManager hotspot workflow. Add passive adapter preflight, distinguish disconnected candidates from busy, unmanaged, unavailable or unknown adapters, and gate Start in the UI.
- Verify tracked profile identity before reporting activation; retain the ownership record when profile/adapter queries fail instead of treating transient errors as deletion. Existing API paths, local authentication and explicit consent unchanged.
- Document host networking limits, password exposure to local process inspection and native hardware acceptance. No guest portal, client connectivity or internet isolation claim. See [Phase 7 guide](docs/OFF_GRID_NETWORKING.md) and [validation](docs/RELEASE_0.3.37_TESTS.md).

## OpenRF v0.3.36 — Phase 6F Offline propagation reports and comparison

- Explicit private JSON export of modeled results and inputs; optional operator-reported point-link received-power comparison with timestamp, receiver/method, uncertainty and matching-condition confirmation. Unknown model residuals remain null. No automatic storage, network or radio activity. See [radio propagation](docs/RADIO_PROPAGATION.md) and [validation](docs/RELEASE_0.3.36_TESTS.md).

## OpenRF v0.3.35 — Phase 6E Discrete modeled radio coverage

- Add opt-in radial coverage modes to the existing local propagation tool: 36 receiver locations, bounded sampling, terrain-dependent margin classifications, north-up point diagram and coordinate list. Unknown data or screened estimates remain unknown. No continuous coverage claim, RF measurement, network activity, new route or storage. See [radio propagation](docs/RADIO_PROPAGATION.md) and [validation](docs/RELEASE_0.3.35_TESTS.md).

## OpenRF v0.3.34 — Phase 6D Modeled radio link budgets

- Add opt-in link budget inputs, a free-space reference and illustrative dominant sampled single-edge loss scenario with missing-terrain and approximation screening. Retain existing terrain, LOS and Fresnel request contracts. No measured RF, new mandatory dependencies, network or transmission activity. See [radio propagation](docs/RADIO_PROPAGATION.md) and [validation](docs/RELEASE_0.3.34_TESTS.md).

## OpenRF v0.3.33 — Phase 6C Sampled Fresnel clearance

- Adds optional first Fresnel zone radius and 60% clearance target in both effective-Earth models, with explicit frequency, separate LOS/Fresnel verdicts, missing-data handling and a purple lower-boundary plot.
- Preserves terrain-only and LOS-only contracts; no mandatory dependencies, network activity or RF measurements. No diffraction or connectivity prediction. See [radio propagation](docs/RADIO_PROPAGATION.md) and [validation](docs/RELEASE_0.3.33_TESTS.md).

## OpenRF v0.3.32 — Phase 6B Sampled radio line of sight

Extend the local terrain profile with opt-in antenna heights above ground, geometric Earth or assumed 4/3 effective radius, sampled interior clearance and obstruction visualization. Missing endpoints or incomplete unobstructed paths remain unknown. No measured coverage, Fresnel or path-loss verdict. Preserve the existing terrain-only API and authentication. See [validation](docs/RELEASE_0.3.32_TESTS.md).

## OpenRF v0.3.31 — Phase 6A Local radio terrain profiles

- Add bounded spherical great-circle HGT sampling, explicit manual endpoints, a gap-aware chart and unverified source attribution. No online, GPS, saved profile or RF verdict. See [Radio Propagation](docs/RADIO_PROPAGATION.md) and [validation](docs/RELEASE_0.3.31_TESTS.md).

## OpenRF v0.3.30 — Browser smoke fixture guard correction

- Queue the three explicit Network Toolkit fixture POSTs (inventory save, selected history deletion and authorized loopback ping) with exact JSON checks in the browser-only guard. Preserve one-shot journal fixture authorization, external blocking, production authentication and CSP. No Phase 6 changes. See [validation](docs/RELEASE_0.3.30_TESTS.md).

## OpenRF v0.3.29 — Phase 5G Regional offline readiness inventory

- Add explicit selected-area local readiness inventory covering raster metadata, vector assets, loopback routing status, nominal terrain cells and reference snapshot freshness. Preserve separate raster verification; no overall readiness or geographic coverage certification. See [Offline Area Manager](docs/OFFLINE_AREA_MANAGER.md) and [validation](docs/RELEASE_0.3.29_TESTS.md).

## OpenRF v0.3.28 — Phase 5F Validated regional raster updates

- Explicitly upload a licensed raster MBTiles candidate for a saved area and existing map, check the staged database and every requested tile slot before publishing under a distinct versioned name, and retain the original unchanged. Select the candidate manually; rollback by reselecting the original. No automated provider updates, freshness certification, in-place replacement or other dataset updates. See [Offline Area Manager](docs/OFFLINE_AREA_MANAGER.md) and [validation](docs/RELEASE_0.3.28_TESTS.md).

## OpenRF v0.3.27 — Phase 5E Selected raster integrity and coverage checks

- Explicitly verify a single installed raster MBTiles package against the selected saved area, with bounded SQLite quick_check and unique XYZ/TMS slot header/size checks. Report missing, invalid, duplicate and serving-zoom-excluded slots independently; report incomplete work without claiming coverage. No full image decoding, provider verification, checksum comparison or other dataset verification. See [Offline Area Manager](docs/OFFLINE_AREA_MANAGER.md) and [validation](docs/RELEASE_0.3.27_TESTS.md).

## OpenRF v0.3.26 — Phase 5D Resumable USGS area acquisition

- Extend the existing explicitly approved USGS area download with one persistent private SQLite checkpoint, per-tile commits, missing-tile retries, pause and explicit discard. Publish only after all requested slots are saved; preserve installed packages. Existing direct helper retains legacy behavior. See [Offline Area Manager](docs/OFFLINE_AREA_MANAGER.md) and [validation](docs/RELEASE_0.3.26_TESTS.md).

## OpenRF v0.3.25 — Phase 5C Raster storage planning

- Extend the authenticated selected-area report with three explicit raster size scenarios, 25% illustrative package overhead, a 64 MiB reserve and a read-only available-space check on the actual map directory filesystem. Unknown free space remains unknown. No space reservation, acquisition or all-dataset capacity guarantee. See [Offline Area Manager](docs/OFFLINE_AREA_MANAGER.md) and [validation](docs/RELEASE_0.3.25_TESTS.md).

## OpenRF v0.3.24 — Phase 5B Offline state and county region presets

- Add a bundled offline directory of approximate historical state and county envelopes, including separate longitude parts for Alaska dateline regions. Populate editable area drafts with bounded default zooms; preserve source provenance for unchanged bounds in saved plans and exports. No downloads or coverage verification. See [Offline Area Manager](docs/OFFLINE_AREA_MANAGER.md) and [validation](docs/RELEASE_0.3.24_TESTS.md).

## OpenRF v0.3.23 — Phase 5A Offline Area Manager foundation

- Reuse saved geographic plans and raster MBTiles inspection; add an authenticated read-only selected-area report comparing declared bounds and zoom ranges, candidate tile slots, local sizes and attribution. No coverage verification, new downloads or pack creation. See [Offline Area Manager](docs/OFFLINE_AREA_MANAGER.md) and [validation](docs/RELEASE_0.3.23_TESTS.md).

## OpenRF v0.3.22 — Phase 4I Saved data, provenance and offline readiness

- Add a read-only local inventory across all 13 Map Intelligence layers, distinguishing missing, saved empty, populated and unavailable snapshots with source dates, import dates, age and warning policies. Refresh after imports; no live provider checks or coverage/basemap verification. Regional snapshot implementation scope complete; automatic acquisition and field testing deferred. See [Map Intelligence](docs/MAP_INTELLIGENCE.md) and [validation](docs/RELEASE_0.3.22_TESTS.md).

## OpenRF v0.3.21 — Phase 4H Hiking trails and terrain elevation

- Add independent offline trail line and reported elevation point snapshots, source metadata and 90-day warnings, vector/raster overlays, and guidance to existing GPX, HGT and route elevation tools. No automatic downloads, route changes or verified height/access. See [Map Intelligence](docs/MAP_INTELLIGENCE.md) and [validation](docs/RELEASE_0.3.21_TESTS.md).

## OpenRF v0.3.20 — Phase 4G Hospitals and emergency shelters

- Add independent offline hospital and shelter point snapshots, source-reported facility details and 90-day hospital / 24-hour shelter warnings, vector and raster overlays. No current availability verification. Record authorized garage/gate control and OpenAutoDiag integration as future work. See [Map Intelligence](docs/MAP_INTELLIGENCE.md) and [validation](docs/RELEASE_0.3.20_TESTS.md).

## OpenRF v0.3.19 — Phase 4F Road closures

- Add independent regional offline road closure and restriction snapshots, point and line geometry, reported authority, reason, direction and schedule, 24-hour age warnings and vector/raster rendering. No live feeds or routing changes. See [Map Intelligence](docs/MAP_INTELLIGENCE.md) and [validation](docs/RELEASE_0.3.19_TESTS.md).

## OpenRF v0.3.18 — Phase 4E Water sources

- Add opt-in regional offline water-source points, source-reported drinking/nonpotable/unknown categories, water type, seasonality and access metadata, 30-day age warnings, and separate vector/raster colors. No verified water quality, availability or automatic data acquisition. See [Map Intelligence](docs/MAP_INTELLIGENCE.md) and [validation](docs/RELEASE_0.3.18_TESTS.md).

## OpenRF v0.3.17 — Phase 4D Public lands and campgrounds

- Add opt-in regional public land polygons and campground points, reported management/designation/type/access fields, independent atomic GeoJSON caches, 90-day age warnings and vector/raster rendering. No automatic feeds, verified access or campsite availability. See [Map Intelligence](docs/MAP_INTELLIGENCE.md) and [validation](docs/RELEASE_0.3.17_TESTS.md).

## OpenRF v0.3.16 — Phase 4C Earthquake and flood snapshots

- Add independent regional earthquake event points and flood polygons with distinct categories, optional earthquake magnitude/depth/event timestamps, cached source warnings and both renderers. No automatic feeds or live alerts. See [Map Intelligence](docs/MAP_INTELLIGENCE.md) and [validation](docs/RELEASE_0.3.16_TESTS.md).

## OpenRF v0.3.15 — Phase 4B Wildfire and evacuation snapshots

- Add separate opt-in regional wildfire incident/perimeter and evacuation polygon layers, bounded atomic GeoJSON imports, source timestamps, source-age warnings and offline cache display on both map renderers. No live emergency feeds, automatic downloads or routing changes. See [Map Intelligence](docs/MAP_INTELLIGENCE.md) and [validation](docs/RELEASE_0.3.15_TESTS.md).

## OpenRF v0.3.14 — Phase 4A Map Intelligence and repeaters

- Add opt-in regional repeater CSV import, atomic local reference snapshot, source-date freshness and attribution, and reported-location markers on both map renderers. No automatic downloads, live status or radio control. See [Map Intelligence](docs/MAP_INTELLIGENCE.md) and [validation](docs/RELEASE_0.3.14_TESTS.md).

## OpenRF v0.3.13 — Phase 3D Network history and integration

- Add one-shot opt-in local persistence for server-generated inventory, ping, gateway, hostname resolution, aggregate Wi-Fi scans and driver busy-time reports. Search, type filter, newest/oldest sorting, page-local comparable historical charts, individual deletion and explicit age-based cleanup. Additive private database table; no automatic network activity or history collection. See [Network Toolkit](docs/NETWORK_TOOLKIT.md) and [validation](docs/RELEASE_0.3.13_TESTS.md).

## OpenRF v0.3.12 — Phase 3C Wireless channel analysis

- Add authorized aggregate Wi-Fi channel charts, nominal 2.4 GHz overlap hints, and optional `iw` current-channel busy-time deltas. Reuse scan driver and lock; no raw AP identifiers, persistence or invented utilization. See [Network Toolkit](docs/NETWORK_TOOLKIT.md) and [validation](docs/RELEASE_0.3.12_TESTS.md).

## OpenRF v0.3.11 — Phase 3B Connectivity diagnostics

- Add one-shot authorized numeric IP ping, IPv4 default gateway check and system hostname resolution with bounded subprocesses, single concurrent run, structured measurements and explicit failure states. No automatic probes, internet reachability claims, history or configuration changes. See [Network Toolkit](docs/NETWORK_TOOLKIT.md) and [validation](docs/RELEASE_0.3.11_TESTS.md).

## OpenRF v0.3.10 — Phase 3A Network Toolkit foundation

- Add explicit read-only local network inventory for Linux-visible interfaces, IPv4/IPv6 addresses, main-table default routes, configured DNS resolvers and WSL hints. No packets, network configuration changes, history or new mandatory dependencies. See [Network Toolkit](docs/NETWORK_TOOLKIT.md) and [validation](docs/RELEASE_0.3.10_TESTS.md).

## OpenRF v0.3.9 — Authenticated browser smoke correction

- Replace CSP-sensitive in-page polling with bounded runner-side evaluation and a locator property assertion for decoded journal media. Keep runtime CSP and all smoke requirements unchanged. Phase 3 remains next. See [validation](docs/RELEASE_0.3.9_TESTS.md).

## OpenRF v0.3.8 — Phase 2E Journal map integration and export

- Add opt-in historical journal markers for vector and raster maps, direct saved entry opening, presence filters and a bounded read-only ZIP export with explicit location/media/link disclosure choices. No new schema or dependency. Unencrypted export may contain sensitive text or media metadata; large selections require narrower filters. See [journal guide](docs/FIELD_JOURNAL.md) and [validation](docs/RELEASE_0.3.8_TESTS.md).

## OpenRF v0.3.7 — Phase 2D Journal application integration

- Add explicit historical snapshots of saved weather readings, RF observations, investigations, survey captures and recorded breadcrumb trips. Browse bounded pages, retain source provenance and units, reject changed selection and stale entry revisions, retain a snapshot if its source is changed/deleted, and open relevant source workspaces without starting live collection. Private additive SQLite table, cascade deletion, bounded snapshot count and four authenticated endpoints. See [journal guide](docs/FIELD_JOURNAL.md) and [validation](docs/RELEASE_0.3.7_TESTS.md).

## OpenRF v0.3.6 — Phase 2C Journal media attachments

- Add explicit local photo and audio attachments for saved journal entries, bounded SQLite BLOB storage, metadata listing, authenticated original downloads, safe previews, revision-checked add/remove and cascade deletion. Browser camera and microphone capture are opt-in and staged until explicit attachment; physical-device testing pending. Existing database backup limit remains 16 MiB; large media collections can exceed it. See [journal guide](docs/FIELD_JOURNAL.md) and [validation](docs/RELEASE_0.3.6_TESTS.md).

## OpenRF v0.3.5 — Phase 2B Journal location integration

- Add optional manual coordinates and explicit local gpsd snapshots, capture-time freshness and accuracy guards, server-authenticated unsaved snapshot tokens, additive nullable location storage, and saved-location map centering. Preserve stacked layout, newest-first sorting, revision protection and legacy text-only edits. No background GPS collection or new routes. See [journal guide](docs/FIELD_JOURNAL.md) and [validation](docs/RELEASE_0.3.5_TESTS.md).

## OpenRF v0.3.4 — Field Journal layout and list controls

- Stack the full-width editor above saved entries at all widths; add whole-journal sort choices, exact tag filtering and clear filters, keeping newest-created first by default. Focus the editor on saved entry selection and hide Delete until a saved entry is selected. No schema or write API changes. Phase 2B remains next. See [validation](docs/RELEASE_0.3.4_TESTS.md).

## OpenRF v0.3.3 — Phase 2A Field Journal foundation

- Add a private local journal workspace with explicit note creation, editing, deletion, categories, tags, literal search and pagination. Add an additive main SQLite table, revision conflict detection, bounded authenticated routes and text-only DOM rendering. GPS, attachments, context references, map layers and export remain future Phase 2 batches. See [journal guide](docs/FIELD_JOURNAL.md) and [validation](docs/RELEASE_0.3.3_TESTS.md).

## OpenRF v0.3.2 — Sidebar startup correction

- Preserve explicit workspace selections during delayed startup, provide visible startup failure reporting and generate a parser-ordered classic runtime from the same modular sources. Correct stale route-count test; no Phase 2 expansion. See [validation](docs/RELEASE_0.3.2_TESTS.md).

## OpenRF v0.3.1 — Phase 1B Field Toolkit integration

- Add an explicit local gpsd snapshot with freshness and accuracy guards, coordinate transfer to calculators, device-local/UTC date controls, and offline HGT point elevation lookup. Distinguish GNSS altitude and course from terrain and compass; calibrated compass unsupported until a compatible driver is implemented and tested. No automatic GPS collection, online terrain fallback, schema changes or new dependencies. See [validation](docs/RELEASE_0.3.1_TESTS.md).

## OpenRF v0.3.0 — Foundation development milestone

- Close planned Phase 0 and Phase 0P development batches following operator-confirmed v0.2.350 installation and CI. Defer further independent review by operator decision; retain residual security, native, hardware and public-release validation requirements. Synchronize all release identifiers, update current roadmap and contributor status, and retain complete history. No new features, schema, API, security-policy or dependency changes. Phase 1B is next. See [validation](docs/RELEASE_0.3.0_TESTS.md) and [acceptance](docs/PHASE_0P_ACCEPTANCE.md).

## OpenRF v0.2.350 — Phase 0P-H repository hygiene and acceptance review

- Organize older release validation records by patch range, preserve the original changelog sequence in six linked archive sections, and verify the generated validation index and local links during preflight. Strengthen generated-file exclusions and archive rejection checks. Record consolidated [milestone acceptance criteria](docs/PHASE_0P_ACCEPTANCE.md) and [validation](docs/RELEASE_0.2.350_TESTS.md). Original expansion roadmap and application behavior retained. Milestone acceptance remains pending.

## OpenRF v0.2.349 — Phase 0P-G expanded development quality checks

- Expand strict mypy and the broader Ruff pass from two to six security-critical modules, sharing one explicit scope. Add targeted Bugbear rules and three measured branch/statement coverage floors without weakening existing checks. Type the local authorization interface, static manifest parser and TLS context factory; preserve transport behavior. Add fail-closed quality-gate regression tests and update developer guidance. Pinned tool execution remains pending in CI. No API, schema or mandatory dependency changes. See [validation](docs/RELEASE_0.2.349_TESTS.md).

## OpenRF v0.2.348 — Phase 0P-F safe rendering and static resources

- Replace the server's static allowlist branches with a validated explicit resource manifest, preserving all 121 registered URLs, shell authentication, MIME/cache controls and approved MapLibre override names. Reject symlinks and special files with descriptor-relative reads. Add escape-by-default text/quoted-attribute templates, migrate selected rows and selector/append sinks to safer rendering, harden raw numeric-field interpolation, inventory remaining markup sinks and add regression tests. Correct stale indirect event dependency coverage. No API or schema changes, new features or mandatory dependencies. See [review and validation](docs/RELEASE_0.2.348_TESTS.md).

## OpenRF v0.2.347 — Phase 0P-E frontend event modularization

- Split the 1,617-line event bindings module into nine feature-specific ES modules and an 11-line explicit re-export facade. Preserve all 67 original function bodies and `app.js` call sites byte-for-byte. Register only the nine new assets in the existing allowlist; synchronize and validate their release-version imports. Adapt existing tests to the real module graph and retain historical source/registration checks. No API, schema, feature, runtime dependency or security-policy change. See [validation](docs/RELEASE_0.2.347_TESTS.md).

## OpenRF v0.2.346 — Phase 0P-D validation follow-up

- Migrate authored validation failures through Survival Library, weather, trail, surveillance, cellular, camera, emergency, mesh, map and report handlers. Keep conversion/parsing rejections close to input parsing and propagate unexpected service faults to the shared HTTP boundary. Preserve completed AI answers when optional autosave fails, with privacy-safe diagnostics. Redact native reader failure status and stop reader on unexpected verification faults. Add real-HTTP fault injection and malformed input regressions; no endpoint paths, schemas or mandatory dependencies changed. Record residual domain diagnostic concerns and shift the remaining 0P-E–H targets by one version. See [validation](docs/RELEASE_0.2.346_TESTS.md).

## OpenRF v0.2.345 — Phase 0P-D HTTP exception boundary

- Introduce an explicit `RequestValidationError` compatible with existing Python validation callers, migrate authored request guards, and unify GET, DELETE, normal POST and early POST exception translation. Unexpected unhandled faults return a generic 500 and type-only warning; disconnects or faults after a response starts close the transport rather than writing a second status. Split sharing start/stop and portable export/restore into four independently registered handlers. Separate raw storage errors from validation for selected binary upload routes; preserve useful validation messages including CHIRP parser guards. Audit broad HTTP catches and inventory residual domain and legacy local catches. No endpoint paths, schemas or mandatory runtime dependencies changed. Some legacy 4xx catches remain; final full-suite and CI confirmation required. See [validation and residual audit](docs/RELEASE_0.2.345_TESTS.md).

## OpenRF v0.2.344 — Phase 0P-C native reader isolation

- Add a capability-gated Landlock ABI 4+ filesystem/TCP defense layer, supervised native reader lifetime, private HOME, descriptor-pinned archive alias, ctime-sensitive identity, conservative missing-IPv6-procfs handling and a script/form-disabled native frame. Guest native browsing defaults off; explicit trusted-local compatibility mode cannot enable guest rendering. Original downloads and non-ZIM operations remain available. Native Kiwix and actual kernel enforcement still require validation. Legacy saved-location fingerprints require reopening and resaving. No mandatory runtime dependencies or schema changes. See [validation](docs/RELEASE_0.2.344_TESTS.md).

## OpenRF v0.2.343 — Phase 0P-B TLS and transport security

- Default guest sharing to HTTPS at the UI, API and service boundaries. Require an explicit `confirm_cleartext: true` boolean for HTTP; never fall back when TLS setup fails. Generate a temporary self-signed certificate with 24-hour backdating and 48-hour future validity, modern ECDHE/AEAD TLS 1.2 suites, and unchanged two-hour maximum session duration. Use Linux suspend-aware BOOTTIME with a conservative nondecreasing portable fallback. Add transport-policy, handshake, certificate-date and expiration regression checks; clarify fingerprint verification and update the remediation roadmap. No schema, route or mandatory dependency changes; HTTP API clients must opt in explicitly. See [validation](docs/RELEASE_0.2.343_TESTS.md).

## OpenRF v0.2.342 — Phase 0P-A guest sharing availability

- Bound guest request-header time and bytes, enforce per-client and global connection limits, authenticate before storage checks, pause and recover from transient storage failures, revoke definite identity changes, reject inventory contention without queuing, limit guest previews, retry incomplete cleanup, and redact unexpected guest worker logs. Preserve selected-file descriptor/revision validation, transport policy and existing routes. Add twelve local-socket and lifecycle regressions, update paused-state UI and document the eight-batch external review extension. No schema or dependency change; see [validation](docs/RELEASE_0.2.342_TESTS.md) and [roadmap](docs/PHASE_0P_EXTERNAL_REVIEW.md).

## OpenRF v0.2.341 — Phase 0N final validation and acceptance review

- Extend private HTTP boundary regression tests to every registered exact route (except public health) and one resolving path for every parameterized route, including early POST handlers; test static alias denial and redact unrecognized paths/methods and malformed HTTP parser diagnostics. Add the Phase 0 completion assessment, residual validation register and explicit milestone acceptance criteria. No feature, route, schema, dependency or access-policy changes. Phase 0 planned implementation delivered, fresh CI and scoped operator acceptance pending; native Kiwix isolation and native/target validation remain open. See [validation](docs/RELEASE_0.2.341_TESTS.md).

## OpenRF v0.2.340 — Phase 0N installation and recovery validation

- Extend the installed-wheel verification with real CLI startup in isolated homes with site-packages disabled, default/reduced service profiles, offline assets, private credential lifecycle, startup collision and permission failure/retry checks, signal shutdown and SQLite integrity. Add three backup/recovery tests for journal sidecars, failed atomic replacement and real optional encrypted WAL snapshots. No application behavior, schema, runtime dependency or security policy changes. Native installers, actual Windows updater/rollback, full optional integration combinations and physical hardware remain unverified. See [validation](docs/RELEASE_0.2.340_TESTS.md).

## OpenRF v0.2.339 — Phase 0N populated-data regression validation

- Add an isolated populated-data compatibility harness that runs trusted prior/current source in separate processes with the same disposable data; compare authenticated API responses, saved settings, records, library metadata, file hashes and SQLite integrity after two restarts. Add two historical-schema/snapshot regressions and a current-source CI restart check. Locally test v0.2.320 and v0.2.338 source upgrades. No runtime behavior, schema, dependency or security-policy changes; actual Windows updater and installed/browser upgrade remain untested. See [validation](docs/RELEASE_0.2.339_TESTS.md).

## OpenRF v0.2.338 — Phase 0H resource ownership follow-up

- Trace and fix both recurring SQLite ResourceWarnings in vector-map test fixtures; assert explicit closure. Protect six database connection setup paths. Track cellular tower and Survival Library catalog workers through shutdown, reject new work after close, recover from thread-launch failures, and roll back cancelled snapshot replacements when cancellation is observed before commit. Preserve recovery-lock ownership on incomplete cleanup. Add six fault-injection regression tests. No schema or dependency change; see [validation](docs/RELEASE_0.2.338_TESTS.md).

## OpenRF v0.2.337 — Phase 0G native reader process hardening

- Restrict the managed Kiwix subprocess environment to basic execution and locale settings, require Linux no-new-privileges through an exec-in-place launcher, close extra descriptors, use a restrictive umask and neutral working directory. Preserve loopback ownership checks and disable policy across admin, guest and AI use. Warn in the native reader UI that the listener is not password-protected. Add three Python security regressions and one frontend assertion. No native HTTP authentication or filesystem/network isolation is claimed; actual Kiwix compatibility remains unverified. See [validation](docs/RELEASE_0.2.337_TESTS.md).

## OpenRF v0.2.336 — Phase 0M endurance and resource checks

- Extend the isolated backend benchmark with bounded mixed read/write/idle cycles, concurrent authenticated GETs, process RSS/thread/descriptor observations, verified request drain, listener closure and SQLite integrity/persisted-count checks. Add three deterministic benchmark contract tests and a short CI endurance smoke without timing or resource floors. Preserve previous performance reports and record final repeat and endurance measurements. No runtime, schema, dependency or security changes. Planned 0M implementation delivered; fresh CI and physical/longer-duration validation remain outstanding. See [validation](docs/RELEASE_0.2.336_TESTS.md).

## OpenRF v0.2.335 — Phase 0M frontend efficiency

- Suspend idle coverage status requests while its panel is not rendered or the browser document is hidden; keep active-transfer polling and explicit refreshes. Replace periodic trail/breadcrumb map attachment checks with renderer lifecycle notifications, including style restoration and listener cleanup. Sort MeshCore contacts using a single pass over message history, preserving the previous ordering. Add deterministic operation-count and lifecycle regression coverage. No API, schema, dependency or security changes. See [validation](docs/RELEASE_0.2.335_TESTS.md).

## OpenRF v0.2.334 — Phase 0M backend optimization

- Optimize bounded observation list conversion without omitting any columns or changing ordering; consolidate exact statistics into one read snapshot. Read inserted observations and captures by ID in the same write transaction, eliminating redundant connections and capture-history scans. Add idempotent session lookup indexes; preserve existing rows and response contracts. Defer bundled QR table imports until a validated guest QR request. Add six regression tests and matched baseline/optimized benchmark reports; see [validation](docs/RELEASE_0.2.334_TESTS.md). No new dependencies or changes to API paths, response schema or security policy.

## OpenRF v0.2.333 — Phase 0M performance baseline

- Add a dependency-free, isolated Linux backend benchmark for fresh startup, idle CPU/RSS, SQLite reads and writes, authenticated HTTP response latency and shutdown. Compare default and reduced-service profiles with deterministic synthetic data, fresh subprocesses and JSON results. Add benchmark contract regression tests and a small CI correctness smoke run without timing thresholds. No runtime optimization, feature, schema or dependency changes; see [methodology](docs/PHASE_0M_PERFORMANCE.md) and [validation](docs/RELEASE_0.2.333_TESTS.md).

## OpenRF v0.2.332 — Phase 0L contributor and maintenance documentation

- Add contributor, developer, private API, driver integration, dependency/redistribution and backup/troubleshooting guides. Generate a static route inventory from literal declarations and check drift in shared preflight. Update documentation navigation and staged release inclusion; preserve historical documentation, roadmap and application behavior. Planned 0L implementation delivered; fresh CI and external license/installer validation remain open. See [validation](docs/RELEASE_0.2.332_TESTS.md).

## OpenRF v0.2.331 — Phase 0L documentation foundation

- Replace the accumulated README and architecture front pages with current guides; preserve both original files byte-for-byte as historical snapshots. Add a root roadmap linked to the original expansion plan, feature inventory, documentation index and Android archive entry point. Record operator-confirmed v0.2.330 CI result and outstanding validation boundaries. Include new root docs in cumulative archive staging; no application behavior, schema, dependency or test-gate change. See [validation](docs/RELEASE_0.2.331_TESTS.md).

## OpenRF v0.2.330 — Phase 0K offline vector worker compatibility

- Resolve root-relative local vector resource requests to absolute same-origin URLs before MapLibre dispatches them to blob-based workers. Preserve external URLs, ordinary HTTP authentication, CSP, offline tiles, and the actual rendered-feature gate. Add regression coverage for URL resolution and bounded CI map failure diagnostics; no simulated tiles or skipped browser tests. The v0.2.329 CI log shows a rendered-feature timeout; the relative worker URL issue is verified independently, but the full browser result still requires CI confirmation. See [validation](docs/RELEASE_0.2.330_TESTS.md).

## OpenRF v0.2.329 — Phase 0K coverage regression protection

- Add 19 deterministic coverage-gate, credential, response-policy, database transaction/recovery and receive-worker failure tests; use disposable SQLite fixtures and mock the encryption boundary where appropriate. Enforce conservative aggregate and critical-module combined branch/statement coverage floors in the existing coverage runner without repeating the suite in CI. No runtime or schema changes; retain all browser and quality gates. Planned 0K implementation delivered, CI validation pending. See [validation](docs/RELEASE_0.2.329_TESTS.md).

## OpenRF v0.2.328 — Phase 0K settings and responsive browser checks

- Extend Chromium tests to local online-address and blank browser-tab preferences, actual opaque preview isolation, real Hardware tab scroll restore/reset, keyboard navigation and drawer focus/inert behavior at 800×600 and permanent sidebar at 1600×900. Reject invalid credentials in HTTP preflight. Preserve all previous 1280×800 map/security gates. No runtime or schema changes. Rendered CI validation pending; see [validation](docs/RELEASE_0.2.328_TESTS.md).

## OpenRF v0.2.327 — Phase 0K map workspace browser tests

- Extend the authenticated Chromium smoke test to real bundled offline vector features (software WebGL) and explicit no-WebGL touch fallback; test essential map controls at 1280×800, destination search, offline tools, observation dialog cancellation, map layer reload persistence and workspace switching. Extend HTTP preflight to offline map style, tiles and glyphs. Keep prior security, error and mutation gates. Local HTTP and targeted regression checks pass; rendered browser confirmation remains pending. No application or schema change. See [validation](docs/RELEASE_0.2.327_TESTS.md).

## OpenRF v0.2.326 — Phase 0K browser harness correction

- Replace Playwright 1.57's service-worker blocking init script with a test-only registration guard that never reads the sandboxed navigator getter. Keep opaque-origin iframe sandbox, real browser CSP checks, request restrictions and uncaught exception gate unchanged. Assert no service workers start or remain registered and exercise the guard in Chromium and Node. No application behavior or schema changes. See [validation](docs/RELEASE_0.2.326_TESTS.md).

## OpenRF v0.2.325 — Phase 0K CI runner compatibility

- Pin both Python test matrix legs to Ubuntu 24.04 to avoid the reported Playwright 1.57 Chromium dependency installation failure on Ubuntu 26.04. Keep browser installation, rendered tests, coverage, quality gates and developer tool versions unchanged. Optional Debian runner unchanged. No application logic or schema changes; Phase 0K remains underway pending rendered CI confirmation. See [validation](docs/RELEASE_0.2.325_TESTS.md).

## OpenRF v0.2.324 — Phase 0K browser and coverage foundation

- Add pinned optional Playwright/coverage development tools, disposable authenticated loopback Chromium smoke tests at 1280×800 with fine pointer and touch emulation, and independent HTTP preflight. Test workspace navigation, tab reload persistence, module status, local assets and browser CSP. Local HTTP checks pass; actual rendering blocked by managed Chromium policy, CI confirmation required.
- Measure first-party Python statement/branch coverage in the existing Python 3.11 CI unit-test stage, retaining the 3.14 suite and all existing gates; run browser gate on 3.11 only. No runtime dependencies, features or schema changes. Phase 0K remains underway. See [browser and coverage contract](docs/PHASE_0K_BROWSER_COVERAGE.md).

## OpenRF v0.2.323 — Phase 0J CI parser compatibility

- Resolve the Ruff 0.11.13 syntax diagnostic reported in GitHub Actions run #241 by splitting the preview-slot regression test setup into separate statements and renaming its `match` mock to `camera_match`. Test assertions, application behavior, pinned tools and lint/type gates remain unchanged. Local Ruff/mypy execution remains unavailable; CI confirmation required. See [validation](docs/RELEASE_0.2.323_TESTS.md).

## OpenRF v0.2.322 — Phase 0J Debian packaging checks

- Inspect Debian payloads without installation; check the actual 64-bit ELF machine, executable permissions, backend version, dependency groups, required notices, safe paths and internal links. Compare managed app files and notices with source when building via the existing launcher.
- Include map/third-party notices and existing data-license texts in Electron installer resources; correct outdated bundled-asset descriptions. No claim of completed redistribution review.
- Add opt-in amd64/arm64 Debian build jobs on manual GitHub workflow dispatch (no new default push build jobs). Synthetic Debian archives exercise both architecture checks without running Electron. Actual installer builds, Ruff/mypy execution and target-platform testing remain pending. See [Phase 0J](docs/PHASE_0J_PACKAGING.md).

## OpenRF v0.2.321 — Phase 0J developer quality and release validation

- Add pinned developer-only Ruff/mypy and packaging tools, conservative first-party lint rules and strict type checking for the router and response policy modules. Run on the Python 3.11 CI leg; no mandatory runtime dependencies or mass formatting. Actual Ruff/mypy execution remains pending (unavailable locally).
- Synchronize frontend cache keys, generated HTML, Electron root versions and bundle example from the canonical Python version. Current-version regression fixtures use that version dynamically; keep archived Android and historical release records unchanged.
- Harden complete ZIP validation against invalid Windows paths, collisions, reserved/private artifact names, invalid manifests and inconsistent release identifiers; validate required source, metadata and frontend inventory. Publish the archive atomically only after successful verification; CI exercises repeatable staged builds. No application behavior, data schema or hardware changes. Phase 0J remains underway. See [Phase 0J](docs/PHASE_0J_PACKAGING.md).

## OpenRF v0.2.320 — Phase 0J packaging foundation

- Add standard Python package metadata with Python >=3.11, zero mandatory runtime dependencies, optional extras for existing integrations, and a local `openrf` entry point. Keep the cumulative ZIP and source launchers unchanged.
- Make GitHub and local testing share one preflight, including tests/tools compilation, best-effort minimum grammar checks, generated HTML and Electron syntax. Add offline temporary wheel build/content/installed-server smoke check; exclude Python build artifacts from ZIP. No wheel publication, new runtime dependency, application behavior or schema change. See [Phase 0J](docs/PHASE_0J_PACKAGING.md).

