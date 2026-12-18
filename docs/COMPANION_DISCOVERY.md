# H3 — Companion remembered-base discovery and client architecture

H3 v0.3.192 adds **explicit, opt-in local UDP port discovery for an already remembered private IPv4 base** and a verified reconnection path in the Linux/WSL reference client. It does not discover unknown bases across a subnet, advertise over mDNS, scan the LAN, modify a phone's network settings, or deliver native Android/iOS apps. Manual QR/address and the [H2 public trust profile](COMPANION_TRUST.md) remain the initial enrollment methods.

## Owner and reference client

1. Start the existing participant pairing service on a specific assigned local IPv4 address, verify its certificate fingerprint independently, and retain the public connection profile with that trust decision. Keep participant credentials separately.
2. Open **Community → Manage → Participants & Pairing → Companion profile, certificate & discovery**. Select **Enable Companion discovery**, review and confirm the explicit consent prompt. It starts a separate small UDP listener on the *same selected IPv4 address*, port **43432**, only for the current pairing session. If that port is unavailable, the enable request fails and the existing HTTPS guest service continues; use the owner-displayed URL/profile.
3. A companion that already trusts this address and leaf may request the current HTTPS port. A reply is an unauthenticated hint, not proof of base identity, session access or reachability. The reference client must successfully perform normal TLS certificate/address validation and exact leaf verification at the hinted port before any HTTP requests. A failed or malformed hint produces a failure; use the currently displayed URL or profile. No automatic retries, neighboring addresses, new certificates or credential forwarding.
4. Disable discovery independently of Community and participant grants, or stop/allow the pairing service to expire. The UDP listener closes with pairing. Restarting pairing always leaves discovery **disabled** until the owner opts in again. A different IP or certificate requires the existing explicit H2 enrollment procedure.

Example (developer probe, replace the actual file path and independently verified fingerprint):

```bash
python3 tools/companion_probe.py verify --discover --profile /path/to/previously-verified-base.json --fingerprint 'FULL_FINGERPRINT_FROM_OWNER'
python3 tools/companion_probe.py status --discover --profile /path/to/previously-verified-base.json --fingerprint 'FULL_FINGERPRINT_FROM_OWNER'
```

The first command sends one datagram then performs a TLS handshake without sending an HTTP request or key. The second additionally prompts privately for the participant key after verification and reads own profile/capabilities. Use ordinary H2 commands without `--discover` for initial pairing. Discovery does not edit the saved profile or change the existing trusted client object; a temporary verified client at the hinted port is returned. Every subsequent HTTPS request revalidates the same identity. The port hint may be lost or rate-limited; do not treat missing replies as proof the base is offline.

## Experimental v1 wire contract

The owner opts in to a UDP/IPv4 listener bound to its selected address, never a wildcard, multicast or broadcast bind. A requesting client uses a connected UDP socket to the previously selected address and port 43432. Linux connected datagrams select the remote peer for incoming traffic; still treat the reply as untrusted (see [connect(2)](https://man7.org/linux/man-pages/man2/connect.2.html)). The request and response are exactly 32 bytes:

| Byte offset | Request | Reply |
|---|---|---|
| 0–7 | ASCII `ORFDCV1Q` | ASCII `ORFDCV1R` |
| 8–23 | 16 random nonce bytes | Echo exact nonce |
| 24–25 | Zero bytes | HTTPS port as unsigned 16-bit big endian |
| 26–31 | Six zero bytes | Six zero bytes |

Client checks length, reply marker, nonce, reserved bytes and port range. Reference client waits up to two seconds for a single reply and reuses the original private IPv4 and trusted certificate; the datagram cannot change either. No fingerprint, device name, invitation, profile, key, participants, session identifier, GPS, content, grant information or owner route is returned. The correct pin must come from the already verified H2 profile, not a network hint.

Server rejects malformed/oversized requests, non-private IPv4 sources and mixing loopback with LAN clients. Equal-size answers, global five-replies-per-second maximum and a single bounded worker avoid application-level response amplification and unbounded per-client state. This is **not** authenticated discovery or a guarantee against denial of service, spoofing, routing or arbitrary private-subnet reachability. Run only on a trusted local network; do not expose/forward discovery or guest HTTPS on the internet. WSL NAT, Windows firewall, Pi networking, hotspot client isolation, Android/iOS networking permissions and background behavior may affect reachability; actual physical network testing is open.

## Native client architecture contract

Keep the Companion as a distinct client of guest APIs, not a port of the Linux owner console or OpenRF Pocket. Flutter and a separate companion/ project in the same repository are approved; see [native plan](COMPANION_NATIVE_PLAN.md); this initial architecture defines boundaries, not a working APK or iOS build.

| Component | Responsibility |
|---|---|
| Remembered base store | Durable public profile tied to exact IP and leaf; human label, last verified address/port, explicit removal. No credential in exported profiles. |
| Platform credential store | One guest key per independently verified base/participant; no URLs, logs, global shared key, background transmission or trust-store modification. |
| Discovery adapter | User-initiated single-IP UDP hint; future permission-aware local discovery adapters may provide candidates only. Never silently add or re-pin bases. |
| Transport/trust adapter | Verify IP, validity, exact leaf and bounded guest API framing; no fallback, redirects, owner APIs or credential transfer to unverified peers. |
| Session/permission controller | Independently authenticate self/profile and capabilities, update presentation on current effective grants, invalidate access on 401/403, expose explicit disconnected/stale state. |
| Data/cache boundary (initial H4) | [Explicit offline event snapshots](COMPANION_CACHE.md) scoped to a base/participant, private storage, bounded retention and access-denial handling. Additional records/media, secure native storage and write acknowledgement semantics remain planned. No implicit write replay. |
| Presentation/navigation | Mobile feed, messages, albums, polls, games, events and shared routes using the existing guest contract. Pairing/credential/recovery UI must never expose keys in logs or screenshots by design. |

Suggested state flow: **Unenrolled → Profile imported (unverified) → Independently verified → Paired → Connected**. On network loss transition to Disconnected; retain last trusted base identity, not an assertion of reachability. A manually requested discovery hint may enter Verifying; only successful pin validation returns to Connected, and only successful authenticated guest reads establish permissions. On changed IP/leaf return to explicit enrollment rather than silently sending credentials. A suspended/revoked identity must show access failure; never reuse stale grants as live access.

H4 v0.3.193 implements a bounded opt-in event schedule snapshot and explicit read synchronization; H5 v0.3.194 adds [opt-in single-hike geometry and revision checks](COMPANION_ROUTE_CACHE.md) and [mutation idempotency design](COMPANION_ACTION_SYNC.md) without automatic replay. H6 v0.3.195 delivers [scoped, session-fenced RSVP receipts and an explicit reference workflow](COMPANION_RSVP.md); H7 Flutter source foundation and shared API models delivered in v0.3.196; H8 native transport/storage and real-device trust gate next. General LAN discovery, platform permission APIs, native credential stores, native builds, queued mutations and actual Android/iOS tests remain separate acceptance work.
