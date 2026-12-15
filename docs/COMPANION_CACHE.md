# Companion offline event snapshot (H4)

OpenRF v0.3.193 introduced an experimental **Linux reference client** for the planned Android/iOS Companion. It is separate from the owner console and browser guest portal; it is not a native app, PWA offline installation, or background sync daemon.

H5 v0.3.194 optionally extends this schedule-only workflow with [one explicitly selected shared hike geometry](COMPANION_ROUTE_CACHE.md). The instructions below still retain only the event schedule unless separate route consent is supplied.

## What is retained

Explicit opt-in stores one schedule for one independently verified base IPv4/certificate and participant ID. Each of at most 32 event records includes only its event ID, title, kind, UTC start, meeting text, details, cancellation state, and optional unverified shared-route name and attribution. No bearer key, participant name, RSVPs, attendance, check-in history, messages, media, GPS readings, route coordinates, bounds, owner data or private trail IDs are stored. Event titles and meeting/details text may themselves contain sensitive names or locations; retain only on your own trusted device.

Exactly one snapshot (up to 256 KiB UTF-8 JSON) and one temporary write are permitted in a dedicated directory. The existing authenticated event-listing endpoint has a separate 512 KiB response cap to accommodate escaped Unicode; other guest response limits are unchanged. Unexpected or excessive input fails without partial refresh.

## Reference workflow (Linux/WSL)

First export the public owner base profile and independently verify its full SHA-256 fingerprint using [H2 trust enrollment](COMPANION_TRUST.md). Use the reference probe's verified `status` command to obtain your own participant ID. Pick a dedicated directory **under your Linux home**, not a project repository, Windows shared drive, synced or shared folder. Its parent must already exist; the tool creates the final directory if missing.

Example, from the OpenRF project root in WSL. Replace the example variables with your actual public profile path, independently verified fingerprint and participant ID. The key is entered privately at the prompt, never in command arguments.

```bash
PROFILE="$HOME/openrf-base.json"
FINGERPRINT='REPLACE_WITH_VERIFIED_FULL_SHA256'
PARTICIPANT='REPLACE_WITH_VERIFIED_PARTICIPANT_ID'
CACHE="$HOME/.openrf-companion-events"

python3 tools/companion_cache.py refresh --cache-dir "$CACHE" --profile "$PROFILE" --fingerprint "$FINGERPRINT" --participant "$PARTICIPANT" --confirm-cache
python3 tools/companion_cache.py offline --cache-dir "$CACHE" --profile "$PROFILE" --fingerprint "$FINGERPRINT" --participant "$PARTICIPANT"
python3 tools/companion_cache.py clear --cache-dir "$CACHE"
```

Use optional `--discover` only with refresh to request H3's remembered-base same-IP port hint followed by pinned TLS verification. Offline and clear make no network requests. Refresh requires explicit `--confirm-cache` every time. Offline output is JSON with `OFFLINE_STALE`, retrieval and expiry timestamps (UTC Unix seconds), `access_verified_now: false`, and a historical-data warning. Only use the cached schedule as a reference; do not infer current cancellations, active memberships or verified arrival.

## Lifecycle and security boundary

- Only explicit refresh performs authenticated HTTPS GETs, with profile and capability checks both before and after fetching events. The existing server remains the authority. These separate calls cannot provide transactional consistency with future revocations or event changes.
- A successful refresh atomically replaces the previous snapshot (including an empty schedule), never merges or replays changes. Each refresh is a read-only operation, not a queued mutation or delivery acknowledgement. Server capability `offline_action_queue` stays false.
- Observed HTTP 401/403 at the verified guest endpoint or a disabled event grant clears the matching snapshot. Ordinary network/TLS/format errors leave the previous historical snapshot intact. A mismatched base or participant does not read or overwrite another identity's snapshot; explicitly clear before switching.
- Offline reads refuse and remove expired snapshots or snapshots whose retrieval time lies in the future relative to the device clock. The 24-hour bound uses the local wall clock and is not protection against tampering with the device clock. There is no running cleanup service: an unread expired file can remain physically on disk until clear or a later operation. The base cannot erase disconnected local data or downloaded GPX files; revocation is not known until successful communication.
- Private plaintext, not encrypted storage: descriptor-relative file operations, owner/mode checks, no final symlinks/hard links on read, a directory lock, bounded input, and atomic file replacement on a suitable Linux filesystem. No promise against privileged malware, an unlocked shared OS account, hostile ancestor directories, physical theft, backups, filesystem snapshots or forensic recovery. Output itself may be sensitive and should not go to shared logs. Clear unlinks the dedicated files; it cannot guarantee physical secure erasure.
- No browser cache changes, new server routes, new project dependencies, automatic writes, check-in or tracking claims. Native clients must supply platform-specific encrypted storage and credential handling, secure lifecycle/expiry treatment and explicit account switching.

## Next

H5 delivered [bounded shared-route geometry](COMPANION_ROUTE_CACHE.md) and [explicit idempotency/acknowledgement design](COMPANION_ACTION_SYNC.md). H6 v0.3.195 delivers [narrow server-side RSVP receipts and explicit synchronization](COMPANION_RSVP.md) without automatic replay. Native platform adapters, real Android/iOS installation, mobile networking and operational acceptance remain open. Existing manually downloaded unverified GPX remains available online where the guest grant permits.
