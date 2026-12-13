# OpenRF v0.3.134 — Phase 16G

Baseline: verified complete v0.3.133 archive (1,762 entries). See [NOAA Weather Radio guide](NOAA_WEATHER_RADIO.md). Experimental sampled reception only. Additive deduplication table and atomic notification source migration; no mandatory dependency or additional background service.

## Validation

- 134 related Python regression tests passed (750 subtests) covering weather, radio, routing, inbox, inventory, trips, backup, frontend assets, authentication and release metadata. The final 12 SAME-focused tests passed (five subtests), including two added after the related run: maximum-length header and random noise, plus isolated backup/recovery and persistent deduplication. Ten tests overlap with the related run. No full Python regression run for this release.
- All 320 JavaScript regression files passed against the final source. All application JavaScript and MJS files passed Node syntax checks.
- All 16 isolated Chromium viewport/theme combinations passed after regenerating optional appearance CSS (1280×800 touch and mouse, 1920×1080 mouse, 390×700 touch; all four themes). Synthetic API and test headers only; checked channel selection, explicit sample start, status, audio control visibility, invalid county handling, test header display and clearing on tab exit. Reproduce with `python tools/check_weather_same_layout.py --chromium /usr/bin/chromium`. No actual broadcast audio playback or audible-chime verification in this matrix.
- Synthetic database upgrade from v0.3.133 preserved 14 snapshot sections and six SQLite databases per stage across two verified restarts. Separate isolated backup/recovery verified SAME notice and deduplication persistence. Authentication, cross-origin rejection, current-clip restrictions and static delivery were exercised over loopback HTTP.
- Offline wheel build, 396 byte-for-byte package file checks and installed loopback/CLI default and reduced-profile startup passed. An initial package-check invocation piped to a short output reader exited on broken pipe; rerun unpiped passed. Python compilation/grammar (607 sources), route inventory (416 routes), version and frontend synchronization, generated appearance CSS and documentation link checks (1,610 links) passed.
- Deterministic release ZIP, manifest/CRC and preservation of every previous archive entry checked separately during final packaging.

Changed implementation: `openrf/weather_same.py`, `openrf/routes/weather.py`, `openrf/storage.py`, `openrf/automation_notifications.py`, `openrf/static/weather-same.js`, `weather.js`, `app-settings.js`, `feature-search.js`, CSS and generated appearance/HTML, static manifest, script order and weather fragment. New Python/JS tests and isolated browser tool; API, roadmap, version and release documentation updated. Existing radio receiver implementation, updater, backup format and external data paths unchanged.

## Limits and next

All decoder data in tests is synthetic, not live RF. Bounded NFM capture and explicit analysis only; no continuous monitoring, live stream, authenticated broadcast identity, validated RF sensitivity, full event/area directory, drift correction or bit voting. No automatic mesh forwarding, native emergency sound, background audio or coverage guarantee. No real receiver, audio hardware, full authenticated Chromium session, Windows installation, GitHub CI or Raspberry Pi performance verified. Message purge is not an all-clear. Use a dedicated emergency weather radio. Preserve outstanding acceptance and complete 16H next, per [roadmap](FIELD_EXPANSION_ROADMAP.md).
