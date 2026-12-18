# OpenRF v0.3.198 — Community participant management

## Scope

H8A moves the owner workflow to Community → Manage → Participants & Pairing. The Feed shortcut and local feature search open it directly. The browser QR still contains the guest address only. Native QR enrollment belongs to H8C. No guest v1 contract changes, new dependencies, database migration, new radio work or Companion update.

Community and Survival Library share one local service. The new owner view filter returns only service availability, time, address choices, HTTPS support and a temporary listener identifier to the other workspace. Both stop buttons confirm and send the identifier of the displayed session. The server rejects stale selections under its existing lifecycle lock. The unfiltered owner status and legacy confirmed stop remain available for compatibility. Guest access, certificate storage and identity locations are unchanged.

## Local results

The Linux preflight ran 2,107 Python tests with 13 skipped and no failures, plus all 357 JavaScript suites. Pinned Ruff and mypy checks passed. Chromium passed the authenticated shell smoke tests for mouse and touch and the 24 combinations of Community layouts and themes. A separate end-to-end run used fresh authenticated browser contexts at 1280×800 and 1920×1080. It exercised both owner workspaces and the HTTPS guest API against a local server with temporary data.

The loopback guest used the downloaded certificate, checked the peer fingerprint before sending credentials, and reused its existing key after the listener restarted. Community was disabled again on restart. Recovery invalidated the previous key. The synthetic v0.3.197 upgrade test checked 14 snapshot sections and six databases through two restarts. Local browser runs used an installed Chromium binary. The physical trust tests in H8D remain open.

## Reproduction

- Run `bash tools/test-openrf-linux.sh`, `python tools/check_feature_completion.py` and `python tools/check_release_bundle.py` from the project root.
- Run `python tools/check_community_layout.py` and `python tools/check_community_pairing.py` with Playwright Chromium installed, or pass `--chromium /path/to/chromium` for a local binary.
- Start the base using a disposable owner and private test data. At 1280×800 and on desktop, open Community from the sidebar and use Feed → Set up / invite participants. Check the first Manage card and confirm no listener opens automatically. Check search for “pairing”.
- Start HTTPS on loopback for local testing. Confirm Community and discovery are off, no files are shared and the QR contains only the guest URL. Compare the fingerprint before entering any code. Check the public export contains only the documented five fields. Create and cancel an invitation. Issue a new code, pair a disposable guest, check profile-only access, grant Community and enable the feed. Suspend and resume. Verify denial and restoration. Recover the key and check the previous one fails. Revoke and forget the disposable identity. Cancel the all-key and certificate reset dialogs and verify no request was sent. Only exercise destructive confirmations against isolated synthetic data.
- Check recent posts, comments and reported-message moderation under Manage. Review photo, poll, event and retention controls. Leave Manage and verify invitation information clears. Return and verify the current session refreshes.
- Stop pairing. In Survival Library, share one test file over HTTPS with the bulletin board enabled. Verify no participant administration appears there. Return to Manage. Cancel the proposed stop and confirm the file session still works. Confirm the stop, then explicitly start pairing. A stale second tab must not stop a replacement session.

## Changed files and limits

Device testing remains open for H8D. No Windows install, hosted CI run, physical phone, Raspberry Pi or RF validation is implied.

The release changes the following files relative to v0.3.197. This list includes generated assets and synchronized version markers.

| Directory | Files |
|---|---|
| `ZIP root` | `openrf-bundle.json` |
| `project/.github/workflows` | `openrf-linux.yml` |
| `project` | `BUNDLE_FORMAT.md`, `CHANGELOG.md`, `README.md`, `ROADMAP.md` |
| `project/docs` | `COMMUNITY.md`, `COMPANION_DISCOVERY.md`, `COMPANION_NATIVE_PLAN.md`, `COMPANION_TRUST.md`, `FEATURE_COMPLETION_AUDIT.md`, `FEATURE_COMPLETION_PLAN.md`, `FEATURE_COMPLETION_REGISTER.json`, `FIELD_EXPANSION_ROADMAP.md`, `GUEST_MOBILE.md`, `GUEST_PAIRING.md`, `README.md`, `RELEASE_0.3.198_TESTS.md`, `REMAINING_ROADMAP.md`, `community-pairing.png` |
| `project/docs/releases` | `README.md` |
| `project/openrf` | `__init__.py`, `survival_sharing.py` |
| `project/openrf/routes` | `library.py` |
| `project/openrf/static` | `app.css`, `community-management.js`, `community-pairing.js`, `event-bindings.mjs`, `feature-search.js`, `index.html`, `navigation-workspaces.mjs`, `resource-manifest.json`, `survival-library.js`, `weather.js` |
| `project/tests` | `community_owner.cjs`, `test_community_frontend_v174.js`, `test_community_pairing_v198.js`, `test_community_pairing_v198.py`, `test_companion_discovery_frontend_v192.js`, `test_companion_profile_frontend_v191.js`, `test_guest_recovery_frontend_v169.js`, `test_guest_security_frontend_v168.js` |
| `project/tools` | `check_community_layout.py`, `check_community_pairing.py`, `check_feature_completion.py` |
| `project/tools/frontend_html` | `page-community.html`, `page-emergency.html`, `script-order.json`, `shell-start.html` |
| `project/tools/openrf-electron` | `backend.js`, `package-lock.json`, `package.json` |
