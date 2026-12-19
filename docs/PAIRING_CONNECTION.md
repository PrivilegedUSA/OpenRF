# Join an OpenRF community

OpenRF v0.3.200 and Companion v0.1.3 · H8C

## On the base

1. Open **Community → Manage → Participants & Pairing**. Select the current private Wi-Fi address. Use an available fixed HTTPS port to keep the address stable between sessions, or leave it blank for Automatic. A developer with an existing rule for 48085 can reuse that port.
2. Choose 15 or 30 minutes, 1, 2, 4, 8, 12 or 24 hours, or **Until stopped**. The default stays 30 minutes. Start pairing. Check the address and remaining time. Until stopped runs while the base process stays active, even when the browser tab closes. Stop it from Manage when finished. It does not restart automatically after an exit, reboot or update. Library file sharing retains its two-hour limit.
3. Enter a community name and the guest’s display name. Leave **Include Community access** off for profile only. Checking it grants access to earlier posts and publishing when Community is enabled. **Enable Community** separately for the current session. Existing grants survive a normal restart, but the Community switch resets.
4. Choose **Create invitation** and show the **private QR** only to that guest. It is usable once, for at most five minutes, including during an unlimited session. Starting another invitation, cancelling or stopping invalidates the previous one. Treat the QR and fallback text like private credentials. Never post or save screenshots of live invitations.

## On the phone

Join the same Wi-Fi, open Companion and tap **Scan invitation**. Scan the private QR beside the guest’s name. The browser QR opens the basic website only. Compare the displayed community, address, name, access and short check with the trusted owner screen, then tap **Join**. If the camera is unavailable, use **Use invitation text** and transfer the private Companion text from **Browser code or no camera** in person. Compare the check before confirming. No system certificate installation is needed.

The selected community reconnects when Companion opens or resumes. The status reflects the last check. Tap **Check connection** to refresh it. Tap a saved entry to switch. Duplicate names are allowed. **Forget** removes that profile and its key from the phone. It leaves other communities and server permissions intact. The owner can revoke access on the base. No shared feed or route content is cached by this build.

**Returning from v0.1.2 or a replacement phone** — Manual test keys do not include a saved community profile. To keep an existing participant and their grants, the owner can select **Recover key** for that person after checking identity. This immediately invalidates the old key, even if the new invitation expires. Scan the recovery QR and confirm. For a new disposable test identity, use a new invitation instead. The original manual profile and fingerprint screen remains under **More → Manual pairing test**.

## Changed address or failed join

- If only the port changed, the owner can enable discovery in **Companion profile, certificate & discovery**. Choose **Find port on this base** on the offline card. This sends a single local query to the selected private IP. A reply is only a hint. The app verifies the original identity and account before saving a new port. A fixed port avoids needing discovery.
- An address or certificate change needs fresh review with the owner. The app never moves a key to another certificate on the strength of a matching name. A certificate reset revokes all participant keys. Avoid resetting it to diagnose ordinary connectivity.
- If a reply was lost, check the roster first. If the phone saved the key, reconnect or retry saving. Otherwise recover the existing person. Create a new invitation only if enrollment never took place. No invitation is resubmitted automatically.
- Connect and troubleshoot locally. Guests do not need firewall commands. The developer-only WSL instructions below apply to the host PC.

## Protocol and storage

The private ORF1 ticket consists of pipe-separated ASCII fields in this order. Version, private IPv4 address with port, SHA-256 leaf fingerprint, UTC expiry in seconds, fresh 24-byte base64url nonce, two unpadded base64url UTF-8 labels (community and person), Community grant bit, then a recovery participant ID or a dash. The first 24 bytes of the SHA-256 digest over the exact ticket, encoded as unpadded base64url, form the existing guest v1 pairing code. A changed ticket produces a different code. The short check helps compare the two screens. The owner display is the trust source. A self-contained QR from an untrusted party cannot identify the intended base.

The phone makes a credential-free probe for the public certificate. The probe rejects the untrusted handshake, keeping only a leaf matching the invitation pin. The normal connection separately checks the IP, dates and exact leaf before sending guest v1 data. The server checks its active invitation and monotonic deadline under the pairing lock, commits the new identity and optional grant together, and consumes the invitation. A recovery keeps the participant ID and existing grant. Neither ticket nor invitation code contains a reusable participant key.

The secure index stores trusted public profiles, selection, identity and last verified time. The key remains separately scoped by certificate fingerprint and participant ID. There is no plaintext fallback. No automatic subnet scanning or background service runs. Phone acceptance remains open in the [roadmap](REMAINING_ROADMAP.md).

## What a failure means

| What you see | What to do |
|---|---|
| Port in use | Check for another local listener or choose Automatic. OpenRF will not silently move a fixed port. Check the bound port before using an existing firewall rule. |
| Address missing or session expired | Restore Wi-Fi and refresh Manage. Compare the actual interface address. Start a new session if needed. Previous participant identities survive a normal stop or expiry. |
| Invalid public profile | Export the JSON again from a running guest listener. A browser URL, PEM file and invitation are different inputs. Use a private LAN address for the phone. |
| Base unreachable | Verify Wi-Fi, local network permission, client isolation, current address and port, service lifetime and host firewall. A timeout alone cannot identify which one failed. |
| Fingerprint mismatch or HTTPS failure | Stop and compare the profile, displayed fingerprint, clock and current base identity. A handshake can also fail on the wrong service or during a network interruption. Never disable verification. Certificate reset revokes all keys and is reserved for explicit recovery. |
| Invitation declined | The code may be incorrect, expired, cancelled or used. A single rejection does not distinguish those causes. Check the pending invitation and roster with the owner. |
| Pairing result unknown | The invitation may have been consumed. The app makes no automatic second attempt. Refresh the participant list first. If the intended participant exists, verify their identity and use **Recover key** if needed. Recovery invalidates their previous key. Issue a new invitation only if no participant was created. |
| Key storage unconfirmed | Keep the ID. Unlock the device, verify HTTPS, then try the saved key first. If it was lost, arrange recovery with the owner. Never store a key in notes or logs. |
| Key saved but follow-up failed | Restore the connection and tap Reconnect. The key can survive a failed API check. |
| No local key or access unavailable | Check the original base, fingerprint, ID, suspension, key replacement and revocation. Removing the key locally and revoking the participant on the base are separate actions. |
| Guest API error | Confirm the correct guest service and compatible v1 build. Truncated data, redirects and incompatible response formats fail closed. |

## Windows and mirrored WSL development only

Keep the owner console on loopback. Never expose TCP 8765, change the default inbound policy, forward the owner console or open an entire subnet for this test. These optional commands apply to the developer PC. Nothing in the release changes the firewall.

First check the network mode, current Wi-Fi address and guest listener in PowerShell. Verify the phone’s Wi-Fi address on the phone.

~~~powershell
wsl.exe -e wslinfo --networking-mode
Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway } | Select-Object InterfaceAlias, IPv4Address
wsl.exe -e ss -lnt
~~~

Continue only for mirrored WSL, on a trusted network where you can manage the firewall. Confirm the guest address and port are listening. Try reconnecting first. If the current rule already works, skip rule creation. For a blocked inbound guest port, use elevated PowerShell. Replace both example addresses and the port with the current values. Use a unique rule name and retain it for cleanup.

~~~powershell
$baseIP = '192.168.4.1'
$phoneIP = '192.168.4.2'
$guestPort = 48085
$rule = 'OpenRF-Companion-Temporary-H8C'
New-NetFirewallHyperVRule -Name $rule -DisplayName 'OpenRF Companion temporary guest test' -Direction Inbound -Action Allow -VMCreatorId '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -Protocol TCP -LocalAddresses $baseIP -RemoteAddresses $phoneIP -LocalPorts $guestPort
~~~

Verify the current profile again on the phone. If the addresses change, revisit the rule and the base profile. Stop the session after testing. The rule outlives the session and can match another program using that port. Remove only the temporary rule you created. If its creation failed or its name already belonged to another rule, leave that rule untouched.

~~~powershell
Remove-NetFirewallHyperVRule -Name 'OpenRF-Companion-Temporary-H8C'
~~~

Microsoft references for [WSL networking](https://learn.microsoft.com/en-us/windows/wsl/networking), [creating a scoped Hyper-V rule](https://learn.microsoft.com/en-us/powershell/module/netsecurity/new-netfirewallhypervrule) and [removing a named rule](https://learn.microsoft.com/en-us/powershell/module/netsecurity/remove-netfirewallhypervrule).

## Acceptance checks

Use a disposable participant and never share real codes, keys or private logs. Check fixed-port restart and stored-key reconnect. Change only the port and verify the new profile with the original fingerprint. Check a stale address, a busy port, a stopped listener, a wrong peer, interrupted Wi-Fi before and after submitting an invitation, expired invitations and denied access. Verify that success and rejection survive an app and base restart. Repeat with no internet. Record redacted results separately for each real phone in the [physical acceptance matrix](REMAINING_ROADMAP.md).
