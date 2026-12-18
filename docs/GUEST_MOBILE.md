# Community on phones and OpenRF Companion foundation (H1)

The base runs the existing isolated, opt-in HTTPS participant service. Use an ordinary phone, tablet or computer on the base's trusted local network; no second OpenRF hardware and no Internet account are required. The owner console remains a separate loopback-only interface. This is a mobile browser experience, not the native Android/iOS Companion app.

## Use on a phone

1. In **Community → Manage → Participants & Pairing** on the base, choose an assigned private IPv4 address, start participant pairing, and explicitly enable Community.
2. Create a one-time invitation for the intended person. Privately supply the code; the URL-only QR or displayed address opens the guest service. Grant Community to the paired participant after they join.
3. Verify the presented certificate against the owner's fingerprint **before** submitting any invitation or durable participant key. Follow [guest pairing and trust recovery](GUEST_PAIRING.md). Do not bypass certificate warnings; ordinary phone browsers may not support trusting the current self-signed server leaf. If verification is unavailable, do not proceed.
4. Join by invitation or reconnect with the saved participant key. The portal shows the signed-in identity and a six-section navigation grid: Feed, Messages, Albums, Polls, Games and Events. All use the same scoped browser cookie and existing permission checks. Sign out from every section; this ends the browser session, not the participant key.
5. The Community feed has a post composer, individual cards, collapsed edit and comment controls and a visible reaction control, and attachment forms when Pillow support is present. Other sections retain their existing workflows. Sign-out and navigation work with JavaScript disabled; there are no external assets. Refresh or send only while connected to the base.

This portal does not keep a browser-side offline database, register a service worker, offer an installable PWA, automatically retry a mutation, or request phone location, camera or notification permissions. Previously downloaded GPX files remain user-managed. No queued/delivered indicators are fabricated. A stopped/restarted listener invalidates its browser cookie; re-open the current displayed URL and reconnect with the saved key. The port and session-specific browser path may change.

## Versioned capability contract (experimental)

Call **GET /api/guest/v1/capabilities** on the guest HTTPS origin after verified pairing, with exactly one `Authorization: Bearer <participant key>` header. This supplements `GET /api/guest/v1/me` and the [existing Community endpoints](COMMUNITY.md). No query string or cross-origin browser access is supported. Example authorized response with Community enabled and optional photo upload available:

```json
{
  "api_version": 1,
  "participant_profile": true,
  "community_available": true,
  "features": {
    "feed": true,
    "comments": true,
    "reactions": true,
    "messages": true,
    "photos": true,
    "albums": true,
    "polls": true,
    "game_invitations": true,
    "events": true,
    "event_routes": true,
    "event_checkins": true,
    "photo_upload": true
  },
  "offline_action_queue": false
}
```

No participant IDs, content, server configuration, certificate or owner metadata is returned. Without an active Community grant **or** session enable, all Community flags are false; the participant profile remains available. Photo upload is false when the optional media backend is unavailable. The feature flags indicate API availability, not that any particular resource exists or that an event is open for attendance. Every subsequent request must independently authenticate and authorize, including after fetching capabilities. An absent, invalid, suspended, recovered or revoked bearer gets 401; invalid Host/origin gets 403; stopped service is unreachable or returns 410. Like existing guest responses this document is no-store. The browser cookie cannot authorize this API. No new private router endpoint. Rendered HTML uses a same-origin-only referrer policy so the existing strict same-origin form POST checks work in browsers; JSON and other responses retain the no-referrer default. No cross-origin referrer or form submission is allowed.

### Client integration guidance

- Start with the owner's URL and independently verified TLS identity. Do not infer identity from the SSID, IP, port or QR URL alone. Keep each base's key and trust decision independent, using a platform's secure credential storage in a future client. Never store bearer keys in URLs or logs.
- Fetch capabilities and own profile on reconnect; hide unavailable features and handle 401/403 from each call. Older base versions may return 404 to capabilities; treat them as unsupported for this initial contract, rather than assuming permission.
- Keep existing guest v1 JSON schemas and bounded paging; do not call owner APIs, proxy arbitrary routes or bypass HTTPS. The base is authoritative for content and permissions. Network errors do not establish mutation success; do not blindly replay non-idempotent requests.
- H2 adds the [public-only trust profile and verified reference client](COMPANION_TRUST.md); supported phone trust enrollment, native secure storage and discovery remain open. Installation, offline caches and queued writes need their own privacy, revocation and idempotency design before enabling them. Native Android and iOS implementation and distribution remain separate planned work, not included here.

H5 adds an opaque route revision to authorized guest event listing route summaries, and a sibling revision in the existing guest route JSON response. The reference client compares these before retaining [one explicitly selected route](COMPANION_ROUTE_CACHE.md); the browser experience, capability schema and offline action queue flag are unchanged.

H6 adds a separate guest-bearer-only [RSVP prepare, submit and receipt protocol](COMPANION_RSVP.md). Existing direct RSVP and browser forms remain; the general queue capability stays false.

PWA evaluation closed in H7: secure contexts and local certificate trust make ordinary guest PWA enrollment impractical; retain the basic browser portal and prioritize the [approved Flutter client](COMPANION_NATIVE_PLAN.md).
