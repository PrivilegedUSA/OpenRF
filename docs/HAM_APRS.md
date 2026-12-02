# Ham Radio Phase 6A — receive-only APRS

OpenRF decodes a limited APRS subset from a local KISS TCP TNC (fixed loopback `127.0.0.1:8001`) or pasted TNC2 monitor text. It never sends bytes on the KISS connection, starts a TNC, keys a radio, acknowledges a message, beacons a location or uploads packets. Configure Dire Wolf separately according to its official documentation (https://github.com/wb2osz/direwolf); use an SDR or physically TX-inhibited radio and disable all autonomous beaconing, digipeating, internet gating and PTT. The TNC is not managed or authenticated by OpenRF. Reception time is the OpenRF receipt time, not on-air time; the local TNC may replay data. No RF verification is implied. No audio modem is bundled.

## Try without equipment

Open Ham Radio > APRS. Paste the following **synthetic test** lines into Decode offline packets (labeled HISTORICAL IMPORT, never live):

```
N0CALL>APRS::TEST     :Synthetic example{42
N0CALL>APRS:>Synthetic status
N0CALL>APRS:!3900.00N/12000.00W-Test
```

Choose messages and enter TEST in the callsign filter. Clear history when finished. No storage beyond the bounded process-memory list (200 entries); only the latest reported position per source and provenance is retained. No map tracks, identity or range claims. All data is lost on application restart. A local TNC connection expires after five minutes or can be stopped manually; no automatic reconnect.

Supported: AX.25 UI text (no layer 3 PID), KISS data frames, TNC2 RF-style headers, simple messages and ack/rej IDs, status, unambiguous untimestamped uncompressed position reports. Compressed/Mic-E, timestamps, ambiguity, third-party packets, objects, telemetry and non-UI AX.25 are not decoded. No APRS-IS or outgoing packet support. Unsupported types are labeled; malformed data is rejected. Next stage: validated receive setup, opt-in own-station reporting and message drafts, privacy-conscious offline map display, then gated TX after physical testing and licensing checks.


## Phase 6B — message draft and offline map snapshot

Save one editable message draft (callsign, recipient, up to 67 printable ASCII characters) and optional own-station comment in the local private SQLite database. This is NOT a send queue. The position plan is manual-only and disabled; no GPS request, coordinate storage, packet construction, scheduling, transmission or automatic acknowledgements. Delete saved draft removes the database row (not a forensic secure erase; backups may retain it).

To view a position, import the synthetic test line above, acknowledge that the report is for your own or an authorized station, and choose Show authorized snapshot on map. The marker is a manually selected browser-memory snapshot, not a live location. Map Layers → APRS snapshot displays its provenance, local receipt/import time and unverified status; hide or clear it there. Clear packet history, revoke confirmation, or reload the page to remove the snapshot. No background refresh, station tracks, external directory, uploads or coordinate persistence. Map rendering follows the existing basemap setting; offline base tiles require a previously installed local map. Actual RF and physical radio tests remain outstanding.
