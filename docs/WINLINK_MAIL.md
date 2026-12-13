# Winlink radio email — initial Phase 17E

Ham Radio → Winlink. Load private mailbox to see up to 200 local records and an indication of whether `pat` or `pat-winlink` exists on the backend PATH. This is not a version, identity, running-service or connectivity check. No external program is executed.

Create an outgoing draft, or manually transcribe an incoming message. Review editable check-in and incident message templates. Address, subject, optional gateway/mode and message are plain text; limits are 160 UTF-8 bytes per short field and 8,000 bytes per message. Stage a saved draft in the local outbox; this is **not** the Pat outbox. Return to drafts to edit. Copy the reviewed text into Pat manually, then optionally record a handoff. That status is an operator assertion only, not a sent or delivered receipt. Manual inbox entries are not synced or authenticated messages. Deletion affects only local records. Refresh after uncertain writes; revisions prevent stale edits.

The local mailbox requires the existing authenticated admin API and explicit confirmation for writes. It is unencrypted in the main database and included in comprehensive backups. No guest exposure, auto-forwarding, automatic network access, credential storage or background service. Leaving the workspace clears the rendered mailbox and unsaved form. Old backups or SQLite free pages may retain deleted content; use trusted storage and encrypted backups.

## Optional Pat client

Pat is an independent open-source Winlink client, see [official site](https://getpat.io/) and [project documentation](https://github.com/la5nta/pat). Install and configure it yourself. Keep the Pat HTTP interface on loopback (`127.0.0.1`), not the guest network. Run `pat http` (or the installed executable name) separately, then use its configured local browser address (commonly `http://127.0.0.1:8080`). Use Compose, Inbox, Outbox and the client's connection status to manage actual Winlink mail. Manually copy each field after reviewing content and recipient. OpenRF does not launch, connect to, read or write Pat's mailbox or authenticate its endpoint. Pat versions, configuration and access controls vary; do not expose an unauthenticated client to other devices.

Winlink account/callsign setup, applicable radio authorization, eligible gateway, compatible modem/TNC and radio are required for RF operation. Telnet uses internet rather than radio. Confirm applicable rules including message content and permitted modes. Amateur radio transmissions are not a private encrypted mail channel. Pat connectivity, modem configuration, RF operation and actual delivery must be independently established. Do not rely on this as a monitored emergency service.

Future work: validated native Pat mailbox integration, verified gateway/transport status, explicit transmission control with authorization, message receipts and hardware tests. No automatic connection or sending in this batch.
