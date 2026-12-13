# Ham logbook and net control — Phase 17F

Open **Ham Radio → Logbook & nets**, then load private records. Create a radio contact, net participant record or ICS-213-style general message. Dates/times are explicitly UTC (YYYYMMDD and HHMM or HHMMSS); frequencies are MHz. Net names identify operator-defined sessions; each participant record represents a manually reported check-in, check-out, traffic or excused status. Records are editable, newest inserted first, and searchable. No radio or call lookup is performed. The combined limit is 1,000 records. The main database is unencrypted; comprehensive records backups include the table. Deletion does not retract exports or backups. Switching tabs clears displayed records and unsubmitted forms. Do not record unnecessary personal information.

## ADI subset

Paste ASCII ADI text into the import control and confirm append. Supported fields are CALL, QSO_DATE, TIME_ON, FREQ (required, MHz), MODE, RST_SENT, RST_RCVD and COMMENT. Other record fields (including BAND, SUBMODE, grids and application fields) are rejected rather than discarded. A header is optional; its metadata is not retained. Imports are atomic, limited to 100 records and 50,000 characters, and duplicates are appended. Export creates a private unencrypted `.adi` file of all QSO records, not net records or messages. ASCII-only values, no angle brackets, and syntactic mode names are supported; full ADIF semantic/enumeration validation and ADX are not implemented. Keep the original file. Reference: https://www.adif.org/315/ADIF_315.htm and https://www.adif.org/316/ADIF_316_Resources_annotated.htm.

## Emergency message records

The general-message workspace records incident, recipient, sender, subject, UTC date/time, message, approval name and optional reply information. It is a local draft/log inspired by FEMA ICS-213, not an official signed or transmitted form. Reference and official forms: https://training.fema.gov/emiweb/is/icsresource/icsforms/. Review before manually relaying; no delivery claims. Contact mapping, dedicated net roster/session summaries, richer ADIF support, official printable form and transmission integrations are outstanding.
