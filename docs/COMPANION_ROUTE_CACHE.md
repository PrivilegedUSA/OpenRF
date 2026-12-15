# Companion selected hike geometry (H5)

OpenRF v0.3.194 extends the [H4 schedule snapshot](COMPANION_CACHE.md) with **one explicitly selected shared hike route**, using the existing isolated participant HTTPS endpoint. This is an experimental Linux reference client, not a native Android/iOS app, background service, map navigation interface, PWA, or actual live GPS feature.

## Explicit operation

Use the same independently verified public base profile, participant ID and dedicated private Linux cache directory as H4. The base must be v0.3.194 or compatible with the route revision contract below. First refresh and inspect the schedule to locate the event ID of the intended hike. The base must currently grant Community event/route access; a hike must have an active shared route.

```bash
# Variables are the actual verified values from the H4 workflow.
# Select one event ID from the saved schedule, not a private trail ID.
HIKE='REPLACE_WITH_SELECTED_EVENT_ID'

python3 tools/companion_cache.py refresh --cache-dir "$CACHE" --profile "$PROFILE" --fingerprint "$FINGERPRINT" --participant "$PARTICIPANT" --confirm-cache --route-event "$HIKE" --confirm-route
python3 tools/companion_cache.py offline-route --cache-dir "$CACHE" --profile "$PROFILE" --fingerprint "$FINGERPRINT" --participant "$PARTICIPANT" --route-event "$HIKE"
```

Normal `offline` still prints the schedule with no coordinates and identifies the selected cached event ID, if any. Explicit `offline-route` prints the validated JSON route with its separate segments, [longitude, latitude] point pairs, unverified source/attribution, retrieval/expiry time, `OFFLINE_STALE_UNVERIFIED` and `access_verified_now: false`. It performs no network request, route calculation, location collection, navigation, check-in or mutation. Its output is sensitive and should not be redirected to a shared log. The existing browser GPX download is unchanged and separate; a manual download cannot be erased by this cache.

Use a schedule-only refresh (omit both route arguments) to drop geometry, or `clear --cache-dir "$CACHE"` to remove the entire snapshot. Only one selected route can be retained; refreshing another replaces it. The private v1 schedule format remains readable, while an opted-in route creates a v2 snapshot at the same dedicated cache filename. Older clients cannot read v2; clear it before downgrading. Maximum file size: 256 KiB for version 1, 512 KiB for version 2, plus one bounded atomic temporary write. The route response has a separate 256 KiB limit, event listing remains 512 KiB, and other responses retain their previous bounds. The shared server route maximum is 5,000 points in 100 segments; malformed points, unknown fields/source, mismatched bounds, distance, count, selected event or digest are rejected, never truncated or stitched across gaps.

## Revision and access lifecycle

The existing guest v1 event listing includes a new `route.revision` field only when a route is visible; the corresponding guest `GET /api/guest/v1/community/event_route/{event_id}` JSON envelope includes `revision` alongside the existing `route` object. It is a SHA-256 digest of the complete route record's sorted-key, compact, ASCII-escaped Python JSON representation (non-finite values rejected). This is an opaque content revision, not a location accuracy statement, signature, identity or authorization credential. Native clients should compare the two opaque server revisions; the Python reference additionally recomputes the digest against the fixed route schema before writing and reading. A native integrity encoding contract must be tested across platforms before implementing native local verification.

- Refresh checks identity and effective event permissions before and after fetching. Route caching additionally requires the effective `event_routes` capability. Both listing and route GET independently enforce current server grants. No server route, schema migration or credential persistence is introduced.
- Once an authorized refresh begins, discard old geometry, while retaining the previous historical schedule until a new schedule is ready. Read the listing, fetch only the selected event's route, and read the listing again; save geometry only if the revisions match at all three reads, the hike remains eligible and final route access is available. The digest detects geometry changes even if display labels and timestamp coincide. There is no automatic retry.
- A 404, changed revision, cancellation, removal or disabled route capability yields a schedule-only replacement where current authenticated listing is available, reported as `UNAVAILABLE` or `CHANGED`. Invalid route data or other errors fail closed without persisting newly fetched data. A legacy base without a revision requires updating for route refresh. Identity mismatch leaves another participant's snapshot untouched; verified 401/403 or event grant loss clears the matching cache.
- A transport failure before authorization is confirmed leaves an earlier snapshot historical until expiration or clear. After authorization, subsequent failed reads do not restore discarded geometry. These separate reads cannot guarantee no change immediately after the final server check. A disconnected client cannot know revocation or route changes.
- Snapshot age is limited to 24 hours of device wall-clock time, with refusal/removal on expired or backward-before-retrieval reads. Unread expired files may physically remain; there is no cleanup daemon. Files are private plaintext, not encrypted; no guarantee against an unlocked compromised account, backup copies, filesystem recovery or physical access. Do not keep sensitive coordinates on shared or cloud-synced storage. Local clear is not guaranteed physical erasure.

All route data is user-imported, unverified geometry, not official navigation, permission to enter property, verified trail conditions or live tracking. Check current conditions and access separately. Future native encrypted storage, navigation integration, offline map tiles, mobile permission/UI and physical device testing remain open.

Next: [H5 action synchronization protocol design](COMPANION_ACTION_SYNC.md); H6 v0.3.195 delivers [narrow server receipts and explicit RSVP synchronization](COMPANION_RSVP.md), not a general offline action queue.
