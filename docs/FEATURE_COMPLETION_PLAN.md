# Feature Completion & Integration — approved intervening workstream

Approved by the project owner on December 13, 2026. Execute after Phase 19 and [Device Security & User Management](DEVICE_SECURITY_PLAN.md), before Phase 20 Comprehensive Software Review. Preserve existing phase numbering. This workstream is planned, not implemented. It is not an excuse to defer known essential behavior indefinitely or a requirement to implement every optional idea before hardware.

## Completion process

1. Audit **all** modules from Phases 0–19 and the device-security workstream against the approved requirements, actual source, release notes, acceptance registers, and user workflows. Reconcile the [recent maturity assessment](RECENT_FEATURE_MATURITY.md) with actual behavior. Maintain a per-requirement status: implemented and tested, partial, missing, hardware/provider-blocked, explicitly deferred, or not applicable with rationale. Record evidence and owner acceptance; never equate initial batch delivery or unit tests with operational completion.
2. Prioritize essential software workflows, privacy/security boundaries, integration and reliability; replace avoidable manual workarounds with validated end-to-end behavior. Plan incremental cumulative patches, grouped by dependency. Reuse existing working code and databases. Preserve offline-first operation, explicit permissions, no unexpected paid services, and isolated guest services.
3. For each module define measurable acceptance scenarios, failure/recovery behavior, migration/backup, resource limits, supported offline paths, and real integration tests where practicable. Perform regression checks and document limits. For hardware/provider-blocked requirements, implement/test the available software boundary, identify required hardware/account and a concrete acceptance test for Phase 21; do not falsely close the gate. Do not invent results.
4. Review remaining gaps with the owner. Proceed to Phase 20 when essential software work is delivered or explicitly dispositioned, outstanding hardware gates have a test plan, and deliberate deferrals remain documented. Phase 20 still performs independent comprehensive review and remediation; Phase 21 still validates real hardware.

## Initial priorities (subject to full audit)

- Device authentication/permissions and secure guest access; real backup recovery, private data and signed update enforcement.
- Automatic authorized team location sharing, authenticated peer invitations, real offline local calls and room lifecycle; mesh/Pocket interoperability where supported.
- Continuous NOAA reception and local warning/audio arbitration; calendar timers, alarms, inventory and trip scheduling with reliable notifications; clearly distinguish device-off limits.
- Winlink/Pat mailbox and gateway integration, ham exam complete official pools, RF measurement metadata and receiver support, authorized direction finding and Bluetooth/Remote ID validation.
- Local model/language pack installation, offline inference, spoken conversation, native audio; media library and background/priority playback.
- Camp albums: isolated authenticated guest uploads, moderation, quotas, sanitization and persistence, approved video slideshow; movie voting/remote playback and mesh game transports as required by the Phase 19 roadmap.
- Earlier phases: use existing acceptance registers to cover navigation/maps, RF/radio, storage, mesh/network, emergency, vehicle diagnostics, animal tracking and any other missing essential functionality. Preserve independent related projects and deferred features.

No fixed patch count or completion percentage is assigned before the audit. Progress will count accepted requirements and explicit dispositions, not just patches. Hardware-only tasks and intentionally deferred optional features are not barriers to beginning physical development, subject to documented owner acceptance.

## Camp community experience — owner request, v0.3.159

Unify camp slideshows, movie night and games in a traditional social-style offline guest community rather than separate disconnected tools. Reuse existing media, poll and game functionality. Proposed interface: a chronological feed with text posts, comments, shared photos and short videos; host/admin-created movie polls and slideshow posts; dedicated games/invitations and optional direct messaging. A participant can join using a phone on the local Wi-Fi/hotspot without internet. No public internet social network or automatic uploads. Exact name and detailed sequencing remain open.

Acceptance planning: separate guest identities/permissions from private device admin sessions; authenticated authorship, per-user voting, server-enforced access for comments and direct messages, consent, blocking/reporting and host moderation; bounded media types/size/quotas, metadata removal for shared copies, safe rendering, album lifecycle and deletion/export. Distinguish participant-to-participant messages from public posts; do not promise end-to-end encryption until designed and verified. Keep emergency traffic prioritized and avoid exposing private maps, investigations, Vault or credentials. Preserve existing offline game and media tools. Implement after Device Security during Feature Completion & Integration, not in the login patch.
