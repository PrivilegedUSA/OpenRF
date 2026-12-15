# Companion action synchronization design (H5; general queue not implemented)

Current OpenRF guest mutations are direct, bounded, currently authorized requests. A disconnected client cannot verify server outcome or current permissions; sending again after a lost response could duplicate a comment or message. The H4/H5 cache client only performs reads. H6 v0.3.195 implements a narrow [explicit RSVP receipt protocol and one-slot reference intent](COMPANION_RSVP.md); the broader queue design below remains planned. `offline_action_queue: false` remains the truthful capability. This design is a prerequisite, not enabled behavior, for later safe explicit synchronization.

## Proposed operation contract

Begin H6 with one narrow reversible action: a participant's own RSVP for an available group event. Keep message sending, media, polls, route changes, check-ins, emergency notifications, calling and location sharing out of that first implementation. Arrival/completion is self-reported, time-sensitive and requires a current explicit check-in; never infer it from saved geometry, automatically send it later as current, or change timestamps to look current.

For a future opt-in versioned guest mutation envelope, define:
- An independently generated random 128-bit or stronger operation ID, scoped to the verified base identity, stable participant ID and a server-issued **mutation epoch**. An ID is not an access token. Never reuse it for a different intent.
- An explicit allowlisted action, validated target ID, canonical typed payload, and a server-observed expected resource revision/precondition (for RSVP, current own RSVP revision including withdraw). No arbitrary URL, owner action, credentials, GPS or client-generated server receipt.
- A bounded lifetime and server time/epoch evidence acquired while connected. A local timestamp is advisory, not grounds for backdating or a guarantee of freshness. Exact retention and limits must be specified in H6; no hidden queue, external account or blind automatic retry.

The server must authenticate and authorize **every** submit and receipt lookup, including duplicates. Reject wrong participant, suspended/revoked key, unauthorized targets, unavailable/cancelled events, closed or changed capabilities, expired operations, stale epochs and conflicts before changing content. Do not disclose other participants' submissions or old receipts after access loss.

Receipt ledger and the corresponding business mutation must commit atomically in the same database transaction, serialized by unique (epoch, participant, operation ID). Reusing the same operation ID with the same validated intent returns the existing minimal deterministic receipt, subject to **current** authorization; differing action/target/payload/precondition with that ID is a conflict, not a second mutation. Never use a successful HTTP transport alone as acknowledgement. A receipt identifies the operation, terminal outcome, resulting version (if applied) and server commit timestamp; it does not claim another person received a message. Receipt lookup should use a bounded explicit operation ID, not cross-participant listing. Do not create a receipt on unknown or transient storage failure. Terminal rejections/conflicts require an explicit new user intent to proceed.

## Local state and user control

| State | Meaning / allowed action |
|---|---|
| Draft | User's local unsent intent; edit or discard. |
| Pending confirmation | Show currently selected base/participant, target and exact intended change. Require current grant and explicit send confirmation. |
| Sending | One in-flight submit with a durable operation ID; no concurrent duplicate dispatch. |
| Unknown | Timeout, connection loss, crash after send, or ambiguous response. Retain operation ID and do an explicit authorized receipt lookup on reconnect. Never claim success or automatically resend. |
| Applied | Only a matched, valid receipt confirms server application; display current state separately. |
| Conflict / denied / expired | Stop. Refresh authorized current state; discard or explicitly construct a different intent with a new ID. |
| Discarded locally | Does not undo a possible server commit. If it was ever sent, state uncertainty must not be hidden. |

Client state must be durable before send in native secure storage; local queue and keys must remain separately scoped, private, bounded and explicitly removable. No auto-send after app launch, network reconnect, base/participant change or a lost response. Only a user-confirmed same intent with still-valid epoch/retention may use the same operation ID for an explicitly supported retry after reconciliation. If receipt retention expired, epoch changed, or lookup cannot establish outcome, do **not** submit it automatically or manufacture a new operation ID to bypass uncertainty. A valid receipt does not establish current RSVP/event state; refresh.

## Retention, restore, recovery and isolation gates

A client retention limit must be shorter than the server's enforceable duplicate/receipt horizon; for a future general queue, exact bounds and admission controls remain to be approved and tested. H6 independently caps receipts at 64 per participant and 4,096 per listener, with five-minute intent proof lifetime and no active-epoch eviction. Once a record is retired, an old ID must not silently become a new operation. Define epoch and expiry validation independent of client wall-clock; reject stale/missing proof rather than accept ambiguous replay. Receipt retention should minimize personal data; store validated intent digest, state and minimal references rather than extra message bodies or secret material. Impose per-participant/global capacities and fail closed when unable to preserve the guarantee.

Restore of an older content database or participant recovery may roll back receipts or authorization. Introduce a mutation epoch/fencing state that cannot silently roll back with a content restore (coordinate epoch changes and guarded restore with a fail-closed reconciliation gate). Keep receipt and mutation atomic, invalidate/fence pre-restore operations and prove consistent recovery after interrupted restore before enabling queue use. If an epoch cannot be recovered safely, disable mutation synchronization and require explicit owner/user reconciliation. Existing participant revocation/suspension and recovery must remain authoritative, not be overwritten by cache or content backup. A newly enrolled IP/certificate is a different base trust decision; never send stale operations to it.

## H6 acceptance requirements and initial delivery

H6 implements only the narrow RSVP server receipt foundation and explicit reference flow, using an expiring proof and a conservative per-listener epoch (receipt lookup cannot span listener restart). The broader native queue acceptance is not closed. Cover success, identical duplicate, changed payload, current permission loss including lookup, valid target/precondition conflict, lost response after commit, database transaction failure before commit, restart, concurrent submits, replay beyond retention/epoch, restore/recovery fencing, and owner-route isolation. Do not claim the full queue feature until native secure storage, data lifecycle, unsupported action behavior and actual platform acceptance have been implemented and verified. No automatic replay, background delivery or check-in inclusion in H6.
