# OpenRF v0.3.173 — Feature Completion D4

Cumulative from supplied v0.3.172. Optional persistent release trust and monotonic verified staging with no runtime API, database, or external updater changes. See [operator guide](OFFLINE_RELEASE_UPDATES.md).

## Validation

- 16 new trust tests passed: independent pin and new-only enrollment, private storage, read-only verification, cross-process persisted floor, exact retry, lower and conflicting same-version rejection, installed/higher floors, altered candidate, existing destination, state-write failure, corrupt/missing state, links/permissions, lock contention, forbidden stage location and alternate signer.
- 23 existing offline release tests passed with real optional Ed25519 backend. Synthetic keys only.

- 19 additional release-builder, version, history, maturity-register and hardening tests passed (58 targeted Python tests total); one Node release asset consistency check passed. API inventory, synchronized versions, maturity register and release history checks passed.

## Changed files

`tools/trusted_release.py`, `tools/offline_release.py` (shared authenticated-copy helper), `tests/test_trusted_release_v173.py`, `.github/workflows/openrf-linux.yml`, `docs/OFFLINE_RELEASE_UPDATES.md`, completion plan/register/generated audit, roadmap, README, changelog, release index and synchronized version files.

## Limits and next step

Optional trusted Linux/WSL command-line workflow. No official key or production signature, automatic install, Windows updater enforcement, key rotation, hardware anti-rollback or protection from same-user/root/storage rollback. Staging advances the accepted floor, not installation; exact accepted candidate retry is allowed while still newer than the installed version. Full regression suite, native Pi/Windows installation, physical power-loss and independent security review remain unverified. D initial scoped software batches delivered; linked-store migration and installer-level trust enforcement remain open. Next E1 Community feed and messaging foundation.
