# Field Toolkit — expansion phases 1A and 1B

Open the Field Toolkit sidebar page. Select Radio, Power, Navigation or Outdoors, choose a calculator, enter values and select Calculate. Mathematical calculators run in the browser using bundled JavaScript. The optional context and terrain controls below call only the authenticated local API; Kiwix is not required. Changing inputs clears stale results. The chosen category follows existing workspace tab/scroll behavior. Values are retained only in memory after a successful calculation, not stored in the database.

- Radio: free-space wavelength and antenna element estimates, frequency conversions, theoretical free-space link budget, dBm/mW/W.
- Power: battery energy/runtime, solar harvest/net charge, DC resistive electrical calculations.
- Navigation: decimal degrees/DMS, great-circle distance and initial true bearing, manual elevation change/grade/slope distance.
- Outdoors: approximate solar events and total daylight using manually chosen local date/coordinates/UTC offset; mean-cycle lunar phase and illumination; manually supplied true bearing and magnetic declination conversion.

All results are mathematical estimates, not live measurements, guaranteed radio coverage or electrical safety ratings. Actual antenna dimensions require tuning; actual radio coverage requires terrain and measurement evidence. Sun times use approximate solar geometry, a level horizon and a standard zenith of 90.833 degrees; polar and near-polar conditions may differ from reality. Lunar calculations use an approximate mean synodic period (29.530588853 days), referenced to Jan 6 2000 18:14 UTC. Dates are limited to 1900–2100. Solar dates default to the device local calendar date and current UTC offset; moon dates default to UTC. Confirm the intended local date and offset, especially for historical/future dates or different locations. Coordinates and offset are illustrative editable defaults, not GPS readings. Magnetic declination must be supplied by the operator. No live compass or precise ephemeris is included. Physical validation is required for sensor capabilities.

Survival Library/Kiwix logic is unchanged. The outstanding user-side Kiwix problem is still pending troubleshooting; do not interpret this release as resolving it.

## Phase 1B (v0.3.1) — field context

- **Read local GPS** performs one explicit authenticated request to the existing loopback gpsd bridge. It requires a receiver visible to Linux, gpsd on 127.0.0.1:2947, a fresh 2D/3D fix and a known horizontal error estimate. No automatic reads, browser geolocation, track recording or external lookup. The panel shows device identity, UTC fix timestamp, coordinates, reported horizontal error, optional altitude/reference and optional course. GPS course is not magnetic or true compass heading at rest.
- Use fresh GPS coordinates in Decimal to DMS, Sunrise & sunset or Local terrain elevation; Distance & bearing has separate start/end controls. A snapshot expires at 15 seconds from its fix timestamp; expired/no-accuracy/invalid fixes cannot populate a tool. Previously copied values are editable historical inputs and are not live updates. Clear GPS snapshot removes the context, not previously copied calculator inputs.
- **Read device time** shows the system-clock snapshot, UTC timestamp, local date and current device timezone offset. Use device date / time copies the local date and current offset to solar calculations, or UTC date to lunar calculations. No independent clock validation or location-based timezone mapping.
- Navigation → **Local terrain elevation** samples installed SRTM-compatible HGT data for a manually entered or copied coordinate. Missing/void tiles return unavailable. Import tiles using the existing offline terrain tools. The estimate is modeled ground elevation, not GNSS altitude, surveyed height or a live measurement. No remote fallback, saved lookup or new download. The initial coordinate fields are editable illustrative defaults.
- Hardware compass is explicitly unsupported: no calibrated driver exists in the current application. Manual declination/bearing conversion remains available. A future compatible sensor requires calibration, reference and physical testing.

Real receiver, Pi touchscreen and hardware compass testing remain outstanding.
