# H2 — OpenRF Companion base trust and reference interoperability

Version 0.3.191 adds a public-only connection profile on the existing isolated participant service and a Linux/WSL Python reference client. This is **not** an Android/iOS app, OS trust installer, CA, automatic discovery service or proof that a phone browser accepts the existing self-signed leaf.

## Companion enrollment and manual diagnostics

The [H8C private invitation](PAIRING_CONNECTION.md) carries a pin from the trusted owner display. It is separate from the public browser QR. Use the steps below only for the reference client or advanced manual diagnostics.

## Export a connection profile

1. Start participant pairing on the base. Choose an assigned private LAN IPv4 address for another device (loopback is local only). Start the existing HTTPS listener; do not expose the private owner console.
2. In Community → Manage → Participants & Pairing → Companion profile, certificate & discovery, choose **Download Companion connection profile**. The exported `OpenRF-Companion-base.json` contains the current guest HTTPS address, public leaf and its SHA-256 fingerprint only. It does not carry invitation codes, session IDs, participant keys, owner credentials, participant records or content. Keep it with the intended recipient; it reveals the base address.
3. Independently compare the entire certificate fingerprint with the value displayed by the owner on a trusted screen or verbally/in person. A QR URL or a profile received over an untrusted channel is not proof of identity. The profile is not signed by an external identity authority.
4. Issue a separate invitation for the intended participant. The profile does not grant access; pairing and Community grants are still independent. Issuing invites, recovery, suspension and revocation work as before.

Schema (illustrative placeholders only; use the actual exported profile):

```json
{
  "format": "openrf-companion-base",
  "version": 1,
  "origin": "https://192.168.4.1:43210/",
  "certificate_sha256": "<64 hex digits or colon-separated SHA-256>",
  "certificate_pem": "-----BEGIN CERTIFICATE-----\n...\n-----END CERTIFICATE-----\n"
}
```

A remembered base in this contract is the **same IPv4 address and exact leaf SHA-256 fingerprint**. In v0.3.199 the owner can [save a fixed port](PAIRING_CONNECTION.md) or use automatic selection. Compare the endpoint after a restart. If the port changes, export a fresh profile and check it against the previously verified address and fingerprint. A changed address or certificate must be treated as a different trust enrollment; do not accept replacement trust automatically. Certificate reset and credential revocation remain the existing [host-controlled procedures](GUEST_PAIRING.md). The profile requires an explicit private IPv4 HTTPS origin with port and trailing slash, no credentials, query, path or fragment; no public address or HTTP fallback.

## Reference client (developer/WSL)

From the OpenRF project directory, with the actual downloaded profile path and full fingerprint read independently from the owner's display:

```bash
python3 tools/companion_probe.py verify --profile /path/to/OpenRF-Companion-base.json --fingerprint 'FULL_FINGERPRINT_FROM_OWNER'
```

`verify` performs the actual TLS handshake and pin comparison without transmitting an HTTP request or secret. Next, only in a private interactive terminal:

```bash
python3 tools/companion_probe.py pair --profile /path/to/OpenRF-Companion-base.json --fingerprint 'FULL_FINGERPRINT_FROM_OWNER'
python3 tools/companion_probe.py status --profile /path/to/OpenRF-Companion-base.json --fingerprint 'FULL_FINGERPRINT_FROM_OWNER'
```

`pair` prompts without echo for the one-time invitation, displays the returned durable key once, then exits. Save it in separate secure credential storage. Do not redirect terminal output or share a screenshot containing the key. The probe stores no credential files and never accepts secrets on the command line. `status` prompts for the durable participant key and reads only the own profile and effective capabilities. No automatic retry if a pairing response is lost; contact the host for recovery. Each HTTPS request obtains a new verified connection; the profile and capability responses are separate snapshots, not an atomic grant transaction. Existing browser login stays unchanged.

For a refreshed port, add `--previous-profile /path/to/previously-verified-base.json` to any probe command. The reference client compares the same address and leaf pin before using the new port. Preserve the previous verified copy in trusted local storage, not an untrusted shared directory. If an address or certificate changes intentionally, verify the new identity in person and explicitly enroll a new profile; existing key reuse must be an explicit operator decision, not automatic credential forwarding.

## Native-client contract

- Maintain independent remembered base identity, public trust material and participant credential entries. Future native storage must use the platform's secure credential facility, separate from exported public connection data; deleting an entry should remove its credential and cached content, not revoke a server identity unless the host actually revokes it.
- Validate the profile strictly and bound its size. Use an application-specific trust context with only the verified leaf as trust material, require certificate validity and the correct IP SAN, and compare the actual leaf DER SHA-256 before writing any HTTP headers/body. Do not install a root globally, permit arbitrary certificates, skip hostname/IP validation or silently accept a changed certificate. The Python reference implementation uses `SSLContext(PROTOCOL_TLS_CLIENT)` with required certificate/hostname validation and an additional exact leaf check; see [Python SSL documentation](https://docs.python.org/3/library/ssl.html).
- Use a direct local connection, no proxy/redirect, exact guest v1 routes, bounded responses and independent authorization on every request. Treat unsupported versions and malformed responses as failures. Capabilities describe availability, not authorization to particular records; hide inaccessible features and handle changing permissions.
- Do not use discovery results as trust. Future discovery should surface address candidates only; the user must independently confirm trust for each base. No automatic GPS collection, background sync, notification registration or traffic beyond the local base is implemented here.
- Android/iOS certificate evaluation, secure credential storage and QR/document import must be implemented and validated per platform. A compatible native client can use the reference contract, but **do not** import this profile as a global CA or click through a mobile browser certificate warning. There is currently no supported automatic provisioning of phone trust. The original browser-only workflow still requires verifiable HTTPS support on the phone.

See [H1 mobile guest browser](GUEST_MOBILE.md) and the [guest sharing and recovery instructions](GUEST_PAIRING.md). H3 adds [opt-in remembered-base discovery and verified reconnection](COMPANION_DISCOVERY.md), plus the native-client architecture. Broader discovery and native platform integration remain open. Physical phone trust, multiple remembered bases, real device tests and native builds remain open.

H4 adds an independent, explicit [offline event cache](COMPANION_CACHE.md) reference tool; no credential persistence, mutation retries or change to the trust enrollment contract.
