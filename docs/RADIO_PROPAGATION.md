# Phase 6 — Radio propagation

## 6A: Local terrain profile (v0.3.31)

Open Field Toolkit → Radio propagation — terrain profile. Import suitable raw HGT terrain tiles through existing offline map tools first, enter two coordinates manually, select 2–501 samples (default 101) and build a profile. The API uses the same local HGT reader and lock as the single-point Field Toolkit lookup. The spherical great-circle path is restricted to 1 m–500 km. All inputs and output stay in the page/server memory; no online requests, GPS reads, saved profile or transmit activity. Imported terrain provenance is operator supplied and unverified. Missing/void samples are null; the chart does not connect gaps. Exact poles and antimeridian coordinates are unsupported by the existing HGT reader; a path crossing them may have an unknown sample. Sampling is not a continuous coverage check. No Earth curvature adjustment, buildings, vegetation, antenna heights, RF measurements or propagation verdict yet.

| Subphase | Scope |
|---|---|
| 6A | Local point-to-point terrain profile — delivered |
| 6B | Radio line of sight and Earth curvature assumptions |
| 6C | Fresnel zone clearance |
| 6D | Modeled path loss and link budgets |
| 6E | Estimated coverage visualization |
| 6F | Offline integration and measurement validation |

Future phases must distinguish modeled performance and measured RF data, and state missing terrain and model assumptions. No coverage guarantee.
