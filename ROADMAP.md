# OpenRF development roadmap

This is the entry point for the existing roadmap, not a replacement or renumbering. The authoritative detailed plans are [Phase 0](docs/PHASE_0_ROADMAP.md) and the [December 4 expansion roadmap](docs/EXPANSION_ROADMAP.md). The latter already preserves all phases 1–13 and 7A–7J; it is unchanged in this release.

## Current sequence (v0.2.350)

Phase 1A shipped in v0.2.269. The original Phase 0A–0N planned batches have been delivered. The operator approved the [Phase 0P external review extension](docs/PHASE_0P_EXTERNAL_REVIEW.md); expansion remains paused pending remediation and [milestone acceptance](docs/PHASE_0_COMPLETION.md). The operator confirmed the v0.2.330 CI run passed; 0K's planned browser/coverage validation is complete for that baseline. Do not infer a passing CI run for newer releases.

| Phase | Planned remaining patches | Status |
|---|---:|---|
| 0L documentation and repository cleanup | 0 | Implementation complete; fresh CI pending |
| 0M performance | 0 | Four planned implementation batches delivered; fresh CI, rendered performance and target-device validation pending |
| 0N full release validation | 0 | Three planned batches delivered; fresh CI and operator/target gates remain |
| 0G native-reader isolation/security | As needed | Revisited in v0.2.337; subprocess hardening delivered; native authentication/isolation and target validation remain open |
| 0H resource warnings/shutdown | 0 planned; fixes as needed | Revisited in v0.2.338: two traced test-fixture leaks fixed; six connection setup guards and two catalog shutdown contracts added; full local regression passed; CI/target validation gates remain |
| 0J installer, ARM64 and redistribution review | As needed | External validation |

Phase 0P-A through 0P-C have implementation delivered in v0.2.342–344; the central 0P-D HTTP exception implementation was delivered in v0.2.345 and the route-local follow-up in v0.2.346. Remaining domain diagnostics and CI validation are tracked in the follow-up release record. 0P-E event modularization is delivered in v0.2.347, with rendered browser and CI validation pending. 0P-F safe rendering and static manifest implementation is delivered in v0.2.348; [review and validation](docs/RELEASE_0.2.348_TESTS.md). 0P-G quality scope and coverage gates are expanded in v0.2.349; [validation record](docs/RELEASE_0.2.349_TESTS.md). Pinned Ruff/mypy execution is pending. 0P-H repository history organization and validation implementation is delivered in v0.2.350; [consolidated acceptance checklist](docs/PHASE_0P_ACCEPTANCE.md). No scheduled batches remain; correction and validation gates remain. Kernel enforcement and actual Kiwix compatibility remain explicit validation gates. Corrections and deferred validation may require additional patches. Software security and stability follow-ups were delivered in v0.2.337–338; the final assessment records residual gates. The proposed v0.3.0 milestone is not a committed version or date. Physical tests remain separate.

## Expansion after Phase 0

| Phase | Work | Status |
|---|---|---|
| 1 | Field Toolkit | 1A delivered; follow-up location/time/terrain/compass integration planned |
| 2 | Field Journal | Planned |
| 3 | Network Toolkit | Planned |
| 4 | Map Intelligence | Planned |
| 5 | Offline Area Manager | Planned |
| 6 | Radio Propagation | Planned |
| 7 | Off-Grid Information & Networking | Planned |
| 8 | Automation & Notifications | Planned |
| 9 | Personal Vault | Planned |
| 10 | Satellite & Digital Radio | Planned |
| 11 | Device Ecosystem | Planned |
| 12 | Hardware Expansion | Planned |
| 13 | Platform Improvements | Planned |

Phase 7: 7A hotspot; 7B browser portal; 7C opt-in information sharing; 7D bulletin board/messaging; 7E permissions; 7F compatible repeaters; 7G self-healing Wi-Fi mesh; 7H HaLow backhaul; 7I distributed copies and selective sync; 7J optional solar/battery relay. Existing individual hotspot/network/library features are not proof of full Phase 7 completion. Ordinary clients connect via standard Wi-Fi; mesh relays require compatible hardware and alternative physical paths. See the detailed expansion plan for constraints. Vehicle diagnostics and global operating-mode switching remain deferred by preference.

Keep one subphase per cumulative patch, preserve working functionality and data, and explicitly record validation limits. Do not mark plans as implemented based on UI presence alone.
