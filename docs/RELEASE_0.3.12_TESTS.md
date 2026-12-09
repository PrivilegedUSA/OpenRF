# OpenRF v0.3.12 — Phase 3C Wireless channel analysis

See [Network Toolkit](NETWORK_TOOLKIT.md). No schema changes or new mandatory dependencies. Real Wi-Fi hardware and authenticated rendered browser validation outstanding.

## Validation completed

- Four new Python tests: frequency groups, deduplication, nominal overlap, explicit authorization, missing adapter, simulated driver counter deltas, invalid/reset/channel-change rejection, real authenticated HTTP, scan lock and cooldown.
- Nine existing network Python tests, five static resource tests and 15 release regression tests passed.
- All 241 JavaScript suites passed, including the new consent, chart and late-response tests. 417 Python source checks passed.
- HTTP-only security and offline map preflight passed; no rendered browser claim. Clean wheel: 296 files verified, default/reduced profiles passed.
- Synthetic upgrade from v0.3.11: 14 snapshot sections, six databases per stage, two restarts. Windows updater not executed.
- API inventory, release versions, 281 validation records and 866 local links checked. Complete archive verification passed.
- The actual Linux development environment reported no visible wireless adapter. Positive channel and counter measurements use fixtures, not physical RF measurements. No physical WSL or Raspberry Pi adapter testing, rendered browser, fresh CI, lint/type or coverage result claimed.

Full Python regression run started but completion was not confirmed at packaging.
