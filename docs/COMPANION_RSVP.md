# Companion explicit RSVP receipt foundation (H6)

OpenRF v0.3.195 implements **one narrow action**, a participant's own group-event RSVP (going/maybe/declined/withdraw), as a separate experimental guest API and Linux reference workflow. Continue using existing guest browser RSVP forms if desired; their direct mutation now also advances the own-RSVP revision. No native Android/iOS app, general offline action queue, automatic retry, message or check-in synchronization is enabled. `offline_action_queue` remains false.

## Protocol (guest HTTPS only)

All requests use the independently verified pinned local guest HTTPS origin, exactly one valid participant bearer header, current enabled Community grant and an active event. Browser cookies, owner endpoints, query strings, redirects, arbitrary actions or target URLs are not supported.

1. `POST /api/guest/v1/community/rsvp_prepare` with JSON object `event_id`, random client-generated 32-hex `operation_id`, and `choice`. No RSVP is changed. The response contains `intent`: exact request fields plus epoch, participant ID, current prior choice, expected own-RSVP revision, expiry tick, and server HMAC proof. The expiry is in the server's local monotonic clock domain; it is not calendar time. The proof authorizes only the exact validated intent, participant credential generation and active listener epoch, and is not a substitute for the bearer credential.
2. `POST /api/guest/v1/community/rsvp_submit` with the **unchanged entire intent**. Authenticate/authorize again and validate the proof, epoch and expiry. In a single serialized SQLite write transaction, check the participant's current RSVP revision/choice, then mutate the RSVP, advance its revision (including a withdrawal tombstone), and insert the corresponding receipt. An identical valid duplicate returns the original receipt without applying another mutation, even if a later RSVP has changed the current state. An operation ID already used for a different intent is a conflict. Existing direct browser/API changes advance revisions, preventing stale expected-state and change-then-return (ABA) overwrites.
3. `GET /api/guest/v1/community/rsvp_receipt/{epoch}/{operation_id}` explicitly reconciles an ambiguous submission. Current access and event eligibility are checked again, and the receipt is visible only to the same participant and credential generation. The response includes `receipt` with exact operation/epoch/participant/event/choice/expected revision, resulting revision, historical server commit UTC timestamp and outcome `applied`. A matched receipt establishes a committed RSVP change at that time, not that it is still current, delivered to another person, or verified attendance.

The protocol uses bounded JSON fields, fixed paths and a 2 KiB POST limit. 400 indicates invalid data, 401/403 denied credentials/access, 404 an absent/ineligible event or receipt, 409 invalidated/expired/conflicting proof or epoch or stale revision, 503 storage failure or full receipt ledger, and 410 a stopped/expired session. No automatic retry on any status or timeout. Read current authorized events separately; if outcome cannot be established, leave it unknown. The existing no-store/isolated guest transport applies. Earlier base versions do not expose these new endpoints; no fallback to direct mutation.

## Expiration, bounds and restore

- A proof is valid for at most five minutes, capped by the current 15–120 minute pairing session. Server monotonic time, not client clock, authorizes submission. No lookup after listener/epoch ends. While the epoch remains active, receipt lookup may work after the submit proof expires.
- A maximum of 64 accepted receipts per participant and 4,096 in an active session. Do not evict accepted operations within the active epoch. Capacity failure changes no RSVP. Ledger is persisted atomically with the RSVP in the existing private participant/Community SQLite store; no authorization/content backup expansion or external service. Participant forget deletes associated receipts and revisions. Cancelled/deleted events no longer expose receipts; active-epoch minimal ledger rows prevent reuse for another target.
- Each newly created pairing listener generates a fresh random epoch and in-memory signing key, transactionally replaces the persistent active-epoch marker and removes old receipts. An older simultaneous instance is fenced on its next database transaction. A stopped-app restore/restart thus invalidates all prior proofs, duplicate attempts and receipt lookups, even if an old database copy is present. **Receipt lookup does not survive a listener restart.** The committed RSVP itself persists normally unless data was restored. Unknown previous outcomes remain unknown; do not recreate or resend automatically. This conservative limit avoids assuming durable continuity across arbitrary restore. Manual live DB replacement and full machine/process snapshots are outside this guarantee.
- Participant credential recovery changes the credential binding; neither a stale proof nor the recovered key can look up a receipt from its prior credential generation. Temporary grant loss/suspension blocks all submit/lookup requests while access is denied; a restored grant with the same key does not by itself invalidate an unexpired unchanged intent. New session, expiry, change in credential or resource revision, and event cancellation/removal fence old requests.
- This is not the long-lived receipt horizon required for a true disconnected queue. Future independent acceptance must prove durable epoch/retirement and restore fencing, native secure storage, conflict UX, and explicit operation reconciliation across restart before enabling queued mutations.

## Explicit Linux reference workflow

From the OpenRF project root use the H2/H4 verified public profile, fingerprint and participant variables; choose a fresh **dedicated private Linux home directory** for the single local intent. Do not use a synced/shared folder or repo. Enter the bearer only at the interactive private terminal prompt; it is never saved in the file nor passed as an argument. The private plaintext intent contains a short-lived server proof and intended choice; do not share it. It is bounded to 8 KiB, mode 0600 within a mode 0700 directory, and uses descriptor-relative atomic writes, no final symlink/hardlink read, directory locking and explicit removal; not native encrypted storage, protection from a compromised OS, nor guaranteed forensic erasure.

```bash
INTENT="$HOME/.openrf-companion-rsvp"
EVENT='REPLACE_WITH_EVENT_ID_FROM_AUTHORIZED_SCHEDULE'

python3 tools/companion_rsvp.py prepare --intent-dir "$INTENT" --profile "$PROFILE" --fingerprint "$FINGERPRINT" --participant "$PARTICIPANT" --event "$EVENT" --choice going --confirm-retention

python3 tools/companion_rsvp.py status --intent-dir "$INTENT" --profile "$PROFILE" --fingerprint "$FINGERPRINT" --participant "$PARTICIPANT"

python3 tools/companion_rsvp.py submit --intent-dir "$INTENT" --profile "$PROFILE" --fingerprint "$FINGERPRINT" --participant "$PARTICIPANT" --confirm-send

# If the outcome is uncertain, do not submit again:
python3 tools/companion_rsvp.py lookup --intent-dir "$INTENT" --profile "$PROFILE" --fingerprint "$FINGERPRINT" --participant "$PARTICIPANT"

# Only after reviewing outcome and uncertainty:
python3 tools/companion_rsvp.py clear --intent-dir "$INTENT" --confirm-clear
```

Prepare stores a READY intent without changing any RSVP. Review the selected event ID/choice/prior choice and base/participant before the explicit submit. The reference client durably records UNKNOWN **before** any submit request, then sends once; only a matched server receipt sets APPLIED. Failed/ambiguous requests remain UNKNOWN, including conflict/error responses; the tool refuses another submit and does not generate a replacement ID. Lookup is explicit, not background polling. If lookup fails or the session restarted, inspect current authorized RSVP and leave the historical outcome unresolved. Local status and clear never contact the base; clear does not undo an RSVP that may already have committed. No response includes the bearer or proof in displayed JSON. Explicit `--discover` for online operations retains H3's exact base IP/leaf verification.

The one-slot tool is a reference implementation, not a production multi-action queue. General synchronization design: [H5 action protocol](COMPANION_ACTION_SYNC.md). Native Android/iOS, actual physical device validation, encrypted intent storage and full cross-restart receipt continuity remain open.
