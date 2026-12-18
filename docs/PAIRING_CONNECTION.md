# Guest HTTPS connection checklist

OpenRF v0.3.199 and Companion v0.1.2 · H8B

## Connect or return

1. On the owner console, open **Community → Manage → Participants & Pairing**. Choose the base’s current private Wi-Fi IPv4 address. Loopback works only on the base. The service stays off until you start it.
2. Leave **HTTPS port** blank for automatic selection, or enter an available port from 1024 to 65535. For a development setup with an existing rule for TCP 48085, choose **48085**. Select a duration and start pairing. Check the actual HTTPS address, port and remaining time. Only a successful start saves the choice. If the port is busy, choose a different one or wait for it to become available.
3. On the same Wi-Fi, open the Companion secure pairing test. Under **Companion profile, certificate & discovery** on the base, download the current public profile. Transfer it privately. Compare the app’s address and the **full fingerprint** with the trusted display. The fingerprint must come independently from the base. Choose **Verify HTTPS**. This check sends no invitation or key. Every subsequent request checks the actual certificate again.
4. **Returning guest** — Leave the invitation empty. Use the participant ID saved when you paired and choose **Reconnect with stored key**. Keep this ID private. If the port alone changed, refresh the public profile. The same address and certificate retain the stored credential scope. A changed address or certificate requires a fresh trust review with the owner. A previously stored key remains scoped to its original fingerprint and ID.
5. **New guest** — After verifying HTTPS, ask the owner for a one-time invitation, enter it privately and choose **Pair securely** once. Save the returned participant ID for this manual preview. The key stays in platform secure storage. The owner must explicitly enable Community for the session and grant the participant access. Signing in alone gives no feed permission.

This is the manual test screen. The QR displayed today opens the browser address only. Single-use native enrollment and remembered communities are [H8C](REMAINING_ROADMAP.md). Ordinary guests do not need ADB, firewall commands or a system trust change on their phones.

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
| Key saved but follow-up failed | Restore the connection, review HTTPS and reconnect with the ID. The key can survive a failed API check. |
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

Continue only for mirrored WSL, on a trusted network where you can manage the firewall. Confirm the guest address and port are listening. Try **Verify HTTPS** first. If the current rule already works, skip rule creation. For a blocked inbound guest port, use elevated PowerShell. Replace both example addresses and the port with the current values. Use a unique rule name and retain it for cleanup.

~~~powershell
$baseIP = '192.168.4.1'
$phoneIP = '192.168.4.2'
$guestPort = 48085
$rule = 'OpenRF-Companion-Temporary-H8B'
New-NetFirewallHyperVRule -Name $rule -DisplayName 'OpenRF Companion temporary guest test' -Direction Inbound -Action Allow -VMCreatorId '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -Protocol TCP -LocalAddresses $baseIP -RemoteAddresses $phoneIP -LocalPorts $guestPort
~~~

Verify the current profile again on the phone. If the addresses change, revisit the rule and the base profile. Stop the session after testing. The rule outlives the session and can match another program using that port. Remove only the temporary rule you created. If its creation failed or its name already belonged to another rule, leave that rule untouched.

~~~powershell
Remove-NetFirewallHyperVRule -Name 'OpenRF-Companion-Temporary-H8B'
~~~

Microsoft references for [WSL networking](https://learn.microsoft.com/en-us/windows/wsl/networking), [creating a scoped Hyper-V rule](https://learn.microsoft.com/en-us/powershell/module/netsecurity/new-netfirewallhypervrule) and [removing a named rule](https://learn.microsoft.com/en-us/powershell/module/netsecurity/remove-netfirewallhypervrule).

## Acceptance checks

Use a disposable participant and never share real codes, keys or private logs. Check fixed-port restart and stored-key reconnect. Change only the port and verify the new profile with the original fingerprint. Check a stale address, a busy port, a stopped listener, a wrong peer, interrupted Wi-Fi before and after submitting an invitation, expired invitations and denied access. Verify that success and rejection survive an app and base restart. Repeat with no internet. Record redacted results separately for each real phone in the [physical acceptance matrix](REMAINING_ROADMAP.md).
