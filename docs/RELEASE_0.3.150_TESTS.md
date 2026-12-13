# OpenRF v0.3.150 — Phase 18C

Initial experimental video extension to the existing manually paired local WebRTC workspace. See [local call guide](LOCAL_VOICE.md). No backend API, database migration, mandatory dependency or background service. Guest and administrative boundaries unchanged. Next 18D.

## Validation

Input v0.3.149 structural verifier passed (1,850 archive entries). Final validation results below.

Limitations: no full Python regression, authenticated browser acceptance, actual camera or peer transport, Windows installation, GitHub CI or Raspberry Pi performance testing. No hard bitrate or energy guarantee. Camera capture is requested during setup and may remain active until hang-up; disabled track is not equivalent to physical camera release. No peer identity authentication or automatic invitations. Device Security remains after Phase 19.

- All 335 JavaScript test files executed individually using Node without nonzero exits, including previous audio-only validation and new dual-media SDP checks. 11 focused Python tests and 27 subtests passed (release history, identifiers, bootstrap and static resources).
- All 16 isolated viewport/theme combinations passed using simulated microphone, camera and peer connection, including audio-only mode, mismatched offer rejection before capture, capture constraints, separate send/view, hang-up and late permission cancellation. Reproduce with `python tools/check_local_voice_layout.py --chromium /usr/bin/chromium`. No real media transport exercised.
- API route inventory, generated HTML/runtime/appearance, release identifiers and 635 Python 3.11 grammar checks passed. Documentation links checked: 1,735. Synthetic upgrade from v0.3.149 preserved 14 snapshot sections and six SQLite databases across two restarts. An initial orchestration command encountered an existing extraction-directory overwrite prompt; the upgrade was run separately and passed.
- Deterministic complete ZIP built with the existing release builder; validate with `python tools/build_release_zip.py --verify <archive>`. No prior managed archive paths removed.

Changed files: local-voice.js, Hardware HTML fragment and generated shell, video SDP regression, extended isolated layout checker, version identifiers, README, roadmap, changelog, local call guide, documentation index and release validation history.
