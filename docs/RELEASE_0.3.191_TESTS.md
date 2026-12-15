# OpenRF v0.3.191 — H2 public Companion trust profiles and reference client

Cumulative release from v0.3.190. The existing private owner pairing status adds one public-only profile; the owner UI offers a JSON export, with no invitation, session ID, participant key, content or owner secret. The reference client validates the independently supplied fingerprint, applies local-only certificate trust and normal TLS identity validation plus exact DER pin before sending credentials, and supports same-IP/leaf reconnection on a refreshed port. No private route changes, database schema migration, additional runtime dependency, system CA changes or native mobile build. Refer to [Companion trust](COMPANION_TRUST.md).

## Local verification

- 51 targeted Python tests passed (six new H2 tests plus guest pairing/security/recovery/mobile, TLS, route registry, domain extraction and project tooling), zero failures or skips. Includes actual TLS reference pairing/profile/capabilities, restart continuity, key recovery, wrong leaf before an HTTP POST, malformed profiles, redirect denial, separate owner/guest access and CLI verification with credential input refused in a noninteractive terminal.
- All 45 Community integration tests passed, including events, media, polls and direct messaging. Local interpreter Python 3.12.16 with Pillow 13.0.0 available (outside the project-supported Pillow range; CI still uses the existing pin).
- All 355 JavaScript regression scripts passed, including H2 public-export field allowlist, mismatched descriptor refusal, stopped-state removal and previous C3 safety controls.
- 700 managed Python sources parsed/compiled; version synchronization, generated frontend, private API inventory, feature register and release-history checks passed. A complete deterministic release archive was built and verified.
- Pinned Ruff/mypy unavailable locally; developer-quality command stopped on missing Ruff. No quality tool settings were changed. Full Python suite/coverage, Python 3.11/3.14 CI and actual browser/phone acceptance were not rerun for this patch.

Reproduce focused H2 tests with `python3 -m unittest discover -s tests -p 'test_companion_trust_v191.py' -v` and `node tests/test_companion_profile_frontend_v191.js`. The comprehensive CI entry point remains `bash tools/test-openrf-linux.sh python3`.

Files: `openrf/companion_trust.py`, `openrf/guest_pairing.py`, `openrf/static/survival-library.js`, `tools/companion_probe.py`, new Python/JS tests, extended cross-listener test, planning/docs and synchronized release metadata. The public-only profile is generated only while participant pairing is running; existing QR remains URL-only. The reference client does not store secrets or perform discovery, follow redirects, retry mutations or expose owner endpoints. Actual phone OS trust enrollment, browser/native interoperability, secure remembered-base credential storage, offline synchronization, WSL install and hardware remain separate gates.
