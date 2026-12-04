# Field Toolkit — expansion phase 1A (v0.2.269)

Open the Field Toolkit sidebar page. Select Radio, Power, Navigation or Outdoors, choose a calculator, enter values and select Calculate. Results are computed in the browser using bundled JavaScript, without API requests or Kiwix. Changing inputs clears stale results. The chosen category follows existing workspace tab/scroll behavior. Values are retained only in memory after a successful calculation, not stored in the database.

- Radio: free-space wavelength and antenna element estimates, frequency conversions, theoretical free-space link budget, dBm/mW/W.
- Power: battery energy/runtime, solar harvest/net charge, DC resistive electrical calculations.
- Navigation: decimal degrees/DMS, great-circle distance and initial true bearing, manual elevation change/grade/slope distance.
- Outdoors: approximate solar events and total daylight using manually chosen local date/coordinates/UTC offset; mean-cycle lunar phase and illumination; manually supplied true bearing and magnetic declination conversion.

All results are mathematical estimates, not live measurements, guaranteed radio coverage or electrical safety ratings. Actual antenna dimensions require tuning; actual radio coverage requires terrain and measurement evidence. Sun times use approximate solar geometry, a level horizon and a standard zenith of 90.833 degrees; polar and near-polar conditions may differ from reality. Lunar calculations use an approximate mean synodic period (29.530588853 days), referenced to Jan 6 2000 18:14 UTC. Dates are limited to 1900–2100. Date inputs default to the current UTC date; select the intended local calendar date for solar calculations. Coordinates and offset are illustrative editable defaults, not GPS readings. Magnetic declination must be supplied by the operator. No live compass, GNSS integration, terrain lookup or precise ephemeris is included. These are follow-up work and physical validation is required for sensor capabilities.

Survival Library/Kiwix logic is unchanged. The outstanding user-side Kiwix problem is still pending troubleshooting; do not interpret this release as resolving it.
