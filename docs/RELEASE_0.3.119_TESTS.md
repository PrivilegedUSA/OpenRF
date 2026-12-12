# OpenRF v0.3.119 — Phase 15F

Base v0.3.118. Settings organization and explicit local system self-test. See [platform plan](PLATFORM_IMPROVEMENTS.md).

## Changes

- Eight Settings tabs: Appearance, System health, Storage, Devices, Peer exchange, Personal vault, Automation and Notifications. Balanced responsive tab grid, stacked labels, consistent field widths, theme-aware form styling and less unused panel spacing. Existing controls remain intact (98 original input, textarea, select and button elements with unchanged attributes); new UI adds 11 controls. The Classic appearance outside Settings is unchanged.
- System health aggregates four existing read-only local API endpoints with explicit activation, partial-result handling, 15-second client timeout, status distinctions, UTC capture time and sanitized JSON export. Optional module statuses represent startup only; hardware inventory does not certify actual operation. Main database quick-check is not a full integrity audit or backup. Other databases and native services require further checks. No remote requests, new API routes, database migrations or dependencies. Existing hardware inventory may query the local BlueZ daemon. Canceling a client request does not necessarily stop server work.
- Existing global feature search now selects the appropriate Settings tab. Tab changes conceal existing vault and peer-exchange sensitive fields; existing session-local tab restore policy retained. System results are cleared when leaving the tab/workspace.

## Local validation

Python 3.13.5 and Node 22.16.0. Across eight Python groups: 1,737 tests, three skips, two initial failures in startup script registration contracts. After updating the declared script order to match the new allowlisted script, both affected suites passed on isolated rerun (7 tests). No unresolved Python failures. All 312 JavaScript suites passed including reruns; three older mock documents lacked addEventListener, corrected by using the same optional listener guard as the existing exchange controllers. Focused Settings tests cover tab navigation, keyboard focus, no implicit diagnostic calls, redacted export, partial errors, and cancellation; existing exchange and appearance tests passed. 581 Python source compilation/grammar checks, API inventory, generated HTML, release versions and generated theme CSS checks passed. Documentation link check passed.

Isolated Chromium layout fixture using the actual Settings fragment, CSS and relevant frontend scripts: 1280×800, 1920×1080 and 390×700, all eight tabs and four palettes without horizontal overflow, stacked labels, field sizing, arrow-key navigation. Fixture does not establish real authenticated app rendering, live device checks, storage persistence or touchscreen usability. Synthetic upgrade rehearsal from v0.3.118: 14 snapshot sections, six SQLite databases at each of three stages, two verified restarts. Windows updater was not executed.

## Manual acceptance

1. Install with the existing updater and start OpenRF. Open App Settings on the target display. Confirm the tab groups replace the single long page, fields are aligned, labels are legible and disabled controls are distinguishable.
2. Switch each of the four appearance palettes; return to Classic. Confirm unrelated workspaces retain their previous appearance. Confirm Settings search results select the right category and reload restores the session tab.
3. Open System health and explicitly run the self-test. Verify unavailable hardware remains unverified. Export and inspect the sanitized JSON locally; no peer IDs, paths, secrets or personal records should appear. Leave System health and confirm the display clears. Existing readiness and storage panels should remain usable.
4. Use disposable data to confirm the existing profile, peer exchange, vault and automation controls still work. Confirm leaving the vault/exchange tab clears sensitive display/drafts. Do not interpret startup/OS inventory as hardware validation.

## Remaining gates

Full authenticated browser testing, physical touchscreen testing, Windows installation, GitHub CI, coverage floors and real hardware remain unverified. No claim of field readiness. Next: 15G storage inventory and management.
