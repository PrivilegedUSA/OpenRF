# OpenRF v0.3.151 — Phase 18D

Initial experimental private group calls. See [local call guide](LOCAL_VOICE.md). Next 18E.

## Validation

- Input v0.3.150 verified with existing archive verifier and CRC check (1,852 entries). Previous source used for upgrade was byte-matched to archive.
- All 336 JavaScript test files passed individually with Node, including room invitation envelope checks, wrong room/slot/mode/nonce and unsupported remote candidates. 11 focused Python tests and 27 subtests passed (release history, version, bootstrap and static resources).
- All 16 isolated group-room viewport/theme combinations passed. The first run reached 15 passes before the command timeout; the narrow touchscreen Night Vision combination was rerun separately and passed. All 16 existing two-person call layout checks passed. Fixture media and WebRTC peers only: tested two independent pair connections, lower-slot offer and higher-slot answer, shared muted capture, stale nonce rejection, independent playback, disconnect, cancellation and workspace cleanup. No actual media transport or physical device exercised.
- API inventory, generated frontend and release identifiers, 636 Python grammar checks, and documentation history/link checks passed. Synthetic v0.3.150 upgrade preserved 14 snapshot sections and six SQLite databases across two restarts.
- Existing release builder: deterministic ZIP, manifest, CRC and previous-path preservation verified. No new runtime dependencies, API routes, database migrations or services.

Limitations: manual trusted-channel exchange only. The room code and participant slots do not authenticate identity or enforce a global membership limit. Each client is limited to two peer connections; no server, remote ejection, guest portal, automatic discovery, background calls or actual multi-device performance tests. Browser camera capture may remain active until leaving. No full Python regression, full authenticated browser acceptance, Windows installation, GitHub CI or physical hardware validation. Device Security remains after Phase 19.

Changed files: local-voice.js, Hardware HTML fragment and generated shell, new room envelope regression and isolated layout checker, README, version identifiers, roadmap and expansion plan, changelog, documentation index, local call guide and validation history.
