# OpenRF v0.2.289 — Kiwix mirror recovery

Cumulative base: v0.2.288. Downloader continues past HTTP, DNS and invalid response failures, excludes the failing lbo hostname, and tries exact HTTPS URLs advertised by official Metalink metadata. Existing jobs retain their pinned archive filename and checksum; partial downloads remain subject to range, size and full SHA-256 validation. External mirror DNS addresses are checked for public routability before opening; this is not a network sandbox. Redirect restrictions remain in place. No arbitrary user mirror URLs.

Tests: 129 Survival Library Python tests passed, including simulated DNS failure, bad response, publisher mirror resume, URL restrictions and all-endpoint failure. Real Kiwix servers, Windows updater and physical hardware not verified. Kolibri language is managed separately in its native interface; this release does not change its configuration.
