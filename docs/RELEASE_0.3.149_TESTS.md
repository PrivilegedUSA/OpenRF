# OpenRF v0.3.149 — Phase 18B

Initial experimental audio-only manual WebRTC signaling, explicit microphone and listening controls, no configured relay or server signaling. See [local voice guide](LOCAL_VOICE.md). Guest portal and private API security unchanged. Next 18C. No new mandatory dependencies, database migration, API endpoint or background service.

## Validation

Input v0.3.148 structural verification passed (1,845 archive entries). Further checks recorded below.

- 334 JavaScript regression files executed individually with Node and zero nonzero exits, including local voice description/address tests (private host candidates, rejection of public/relay/alternate media, size limits). 11 focused Python tests and 27 subtests passed (bootstrap, static resource manifest, release identifiers/history). API inventory, generated runtime, generated appearance and generated HTML checks passed. 635 Python source files parsed with Python 3.11 grammar compatibility. Release history tool checked 1,729 local documentation links.
- All 16 isolated Chromium viewport/theme combinations passed with a synthetic peer connection and synthetic microphone (not actual WebRTC transport): offer/answer workflow, rejection before microphone access, explicit mute/listen, hang-up, tab exit and delayed permission cancellation. Reproduce with `python tools/check_local_voice_layout.py --chromium /usr/bin/chromium`. Attempted real browser HTTPS fixture navigation was blocked by administrator policy before negotiation; no real audio/ICE path was exercised. No bypass attempted.
- Synthetic upgrade from v0.3.148 preserved 14 snapshot sections, six SQLite databases and two verified restarts. No Windows updater execution.
- Cumulative release builder uses existing deterministic standard ZIP format; verify manifest, CRC and previous-entry preservation against v0.3.148.

Limitations: no full Python regression, authenticated browser acceptance, real peer transport, physical microphones, speakers or Raspberry Pi, Windows installation, or GitHub CI validation. Manual trusted signaling and local IPv4/mDNS compatibility only; no peer identity authentication, network routing guarantee, guest portal calling, background operation or automatic invites. No security certification. Device Security & User Management remains scheduled after Phase 19.

Changed files: local-voice.js, Hardware HTML fragment, startup script and static manifests, generated shell and version identifiers, new JS regression and isolated layout checker, roadmap, README, changelog, guide, release history and validation record. Existing guest/administrator separation and backend routes unchanged.
