# Survival Library — cumulative hands-on validation (v0.2.288)

This is a test plan, not a claim of actual installation or hardware verification. Install the latest cumulative ZIP with the standard Windows updater. Restart OpenRF. Keep backups of important files; use internal WSL storage first, then a known healthy external drive. Never use valuable originals as destructive test fixtures.

| Phase | Check | Expected result |
|---|---|---|
| 1 | Open Emergency → Survival Library; use default local folder; import/copy small known reference files and scan | Inventory, free space, search and existing emergency references work; settings survive restart |
| 1 | Change/disconnect a disposable test storage drive; reconnect | Missing/unavailable states shown; no silent replacement or writes to a different drive |
| 2 | Install native Kiwix tools separately; open a small genuine ZIM | Reader starts on loopback only; navigation works; stop and application shutdown stop the reader |
| 3 | Refresh catalog online, filter language/category/size; disconnect internet and restart | Last successful catalog remains available; failed refresh does not erase it |
| 4 | Pick a small archive from the catalog; inspect actual publisher checksum availability; start, pause, resume, restart | Correct progress, partial recovery, checksum validation, one indexed final archive; no overwrite. If Kiwix supplies no SHA-256, report the unsupported download rather than weakening validation |
| 4 | Cancel a disposable partial download; simulate low space with a small test filesystem | Clear failure/cancel state; existing complete archives preserved |
| 4+ | Disable internet, with no library folder configured | All 12 built-in handbook topics are searchable and readable |
| 5 | Search a real ZIM with full-text index; bookmark a result; change page while status polls | Article stays open; bookmark/favorite works after restart; no in-frame history claim |
| 5 | Disable and clear reading history | History is cleared; bookmarks remain |
| 6 | Import TXT, HTML, EPUB, PDF, audio and video fixtures; change category/title | Safe inert text previews, EPUB chapters, browser-supported PDF/media, metadata survives restart |
| 6 | Test a duplicate name, interrupted import, playback seek, unsupported codec | No overwrite, clear error, range streaming works with browser-compatible media |
| 7 | Preview overlapping packs in compact and illustrated modes | Real catalog sizes/edition availability, missing resource notices and exact-archive deduplication; staged downloads remain paused |
| 8 | Use a private trusted test LAN, select two non-sensitive files, start sharing, open on another phone | Only selected files visible after password; direct text preview and file save; main API inaccessible. HTTP unencrypted; never test on public Wi-Fi |
| 8 | Stop sharing or allow expiry; export manifest and copy test files with timestamps preserved | Guest access closes; import restores matching labels only; notes/history/passwords not exported |
| 9 | Check optional services when absent | Clear unavailable state; no installation, model pulls or startup requests |
| 9 | Separately install/configure Ollama with cloud disabled, add a small installed model, disconnect internet; ask a handbook question | Answer and actual source excerpts shown; no claim of factual validation; normal UI remains usable |
| 9 | Select one TXT reference while leaving a second private test file unselected; ask a question with a distinctive matching term | Selected excerpts only; no unselected material; no-source response for unmatched terms |
| 9 | Restart and confirm answer/history not saved by OpenRF; test model timeout and inadequate memory | Clear unavailable/error state, no automatic cloud fallback; evaluate daemon logs separately |
| 9 | Install Kolibri separately, import a small channel, start it on default port 8080; disconnect internet | Link opens correct local learning server; lessons work independently of OpenRF |

| Enhancement 1 | Select a text-based PDF and EPUB, search a distinctive term without AI | Correct page/chapter excerpt and original reference link; no model needed |
| Enhancement 1 | Restart, search again; clear cache; modify a disposable source and rescan | Cache reused; clearing preserves original; stale revisions rejected |
| Enhancement 1 | Test missing Poppler, scanned/encrypted PDF and oversized files | Clear unsupported/limited status; no fabricated text or OCR |
| Enhancement 1 | Use optional local model with selected PDF/EPUB sources | Same retrieved excerpts and page/chapter evidence shown; AI claims remain unverified |

| Enhancement 2 | Select two real indexed ZIMs and search with internet disconnected, while another archive is open | Relevant excerpts identify original archive/article; main reader stays open; clicking a source opens it explicitly |
| Enhancement 2 | Test missing Kiwix, no search index, changed archive and a local model with ZIM references | Clear errors or skip notices, no internet fallback, source IDs and original locations |

## Deployment gates

- WSL browser and Electron: verify layout at 1280×800 and 800×480, reading controls, PDF viewer/codec support and guest networking. WSL NAT/firewall may require separate configuration.
- Raspberry Pi OS ARM64: verify dependency availability, startup, USB/SSD permissions, storage identity and hard-link support, touchscreen usability, heat and battery draw. Record measured model latency, RAM and thermal throttling, not estimates presented as measurements.
- Verify all licenses and attribution for externally downloaded content. Medical and technical snapshots can become outdated.
- Keep main OpenRF API on loopback; optional guest sharing uses a distinct temporary listener. Review separate Ollama and Kolibri configuration before any network use.
- Known deferred work: live Kiwix compatibility and publisher checksum behavior; automatic whole-library AI retrieval; encrypted guest transport; full-fidelity guest ZIM rendering; QR and automatic bulk library transfer; model provisioning and full Kolibri administration.

### Phase 12 — guest ZIM browsing

- On a trusted private LAN with `kiwix-serve` installed, share two known ZIMs and leave a third unselected. On a phone, authenticate, choose Browse archive, search, open an article and follow an internal link. Repeat with the other shared archive; verify the unselected archive and main API cannot be reached. Guest results should be text only; images and original formatting are intentionally omitted.
- Verify wrong password, missing Kiwix, no search index, changed archive, simultaneous guest requests, session expiry and explicit stop. Host reader and bookmarks/history should remain unchanged. Check that the guest Kiwix process terminates. No external URLs should be fetched.

## Phase 13 — guest connection QR

- [ ] Start a selected-file session on an assigned private LAN IPv4 address. With the phone on the same network, scan the code and verify the decoded address equals the displayed guest URL.
- [ ] Verify the password is still required, and that unshared files/main API are inaccessible. Stop or expire the session; the old address should no longer work and the QR should clear on the next status refresh.
- [ ] Check loopback warning, manual URL fallback, dark/light theme contrast and touchscreen sizing. Disconnect internet and repeat.


## Phase 14 — optional HTTPS sharing

- [ ] With OpenSSL installed, start an HTTPS session; check the HTTPS URL, QR and displayed fingerprint. A normal unmodified guest trust store should reject the temporary self-signed certificate. Inspect and compare the exact SHA-256 fingerprint before entering credentials; stop if verification is unavailable.
- [ ] Verify authenticated selected files, ranges, text and ZIM browsing; wrong credentials and unshared resources remain inaccessible. Stop or expire the session and check the fingerprint and QR clear. Start a new session and confirm the certificate changes.
- [ ] Test missing OpenSSL or failed certificate generation: no HTTP fallback/listener. Explicitly select HTTP only on a trusted test network and verify the unencrypted warning. Confirm no keys persist in library storage and test phones, WSL and Pi independently.

## Phase 15: portable copy

- Use a healthy dedicated destination folder; preview selected and all indexed files; verify free-space/conflict indicators. Copy a small folder and a large archive; confirm SHA-256 independently and original file preservation.
- Pause during copy, restart OpenRF, resume explicitly, and compare final content. Disconnect/reconnect the same external drive safely between operations; test a replacement drive and conflicting destination file. Verify no overwrite.
- Switch to the destination on the same installation and scan; verify titles/categories. On a second installation scan and import the generated portable manifests; verify no private notes/history. Check filesystem hard links, fsync and timestamp precision on WSL and Raspberry Pi.

### Phase 16 — local model management

- [ ] With Ollama absent, refresh manager; controls remain disabled and other library features work.
- [ ] With trusted local-only Ollama running, verify inventory, approximate size and RAM estimates; verify free storage independently.
- [ ] Decline download confirmation; no pull starts. Confirm a small preset; verify blob progress, registry errors, inventory and duplicate prevention. Refresh the page mid-pull.
- [ ] Disconnect internet after installation; use the model with selected local references. Verify sources and latency.
- [ ] Confirm removal of a disposable test model; verify inventory and assistant selection update. Check other Ollama clients first.
- [ ] On WSL and Raspberry Pi, verify actual available RAM, model-store location and disk space; check restart/retry behavior. No real daemon/registry/hardware tests in development.

## Phase 17 — Kolibri education management

- [ ] Without Kolibri installed, service status reports unavailable and CLI controls stay disabled; all other library functions work.
- [ ] Install/init Kolibri with the same OS user and home as OpenRF (or use the native UI if a separate service account is required). Confirm port and home before running CLI commands.
- [ ] List channels and compare against native Kolibri Device content inventory. Check free space in actual content storage separately.
- [ ] Export a small trusted channel on another Kolibri installation. Mount its drive and scan the `KOLIBRI_DATA` directory. Confirm the ID and import, verify both stages, then check native inventory.
- [ ] Disconnect internet and open several lessons, videos and exercises in native Kolibri; confirm completeness yourself.
- [ ] Test missing media and interrupted import using disposable test content, not the only copy. Check native logs and retry manually.
- [ ] Confirm course administration, student privacy, and network permissions remain native Kolibri responsibilities.
- [ ] Verify WSL and Pi browser launch and alternate-port behavior; no automatic Kolibri service start or install.

## v0.2.281 — layout checks

Confirm six Emergency tabs stay in one row (horizontal scroll at narrow widths); scroll and verify the sticky bar hides underlying content. Check handbook spacing, search filtering, the full-width folder field and separate wrapping storage action row. Use a healthy local filesystem for initial tests.

## v0.2.285

Check all four Survival Library tabs and Manage models through the real HTTP server. Ollama must have a downloaded local model before asking a question. With no models installed, use the model manager or explicitly run `ollama pull qwen2.5:1.5b` in a Linux terminal.

## v0.2.286 — follow-up

- Keep local AI approval checked for the current open page, not persisted across reloads. Every question still requires explicit submission; model download/removal confirmations remain separate.
- Switching Survival Library subtabs or using Back to library navigation scrolls to the library card, below the sticky Emergency tabs, instead of the page top.
- Place storage configuration shortcuts inside the indexed-library and archive-download cards, not as standalone rows above them.
- Save completed local AI answers manually, or opt in to automatic saving in Settings. Search, reopen and delete saved snapshots (question, model, answer and original excerpts) without inference. Private SQLite storage; off by default, maximum 500 entries; not shared or exported.

Check approval remains selected after an answer, clears on reload, and prevents inference when unchecked. Check subtab changes from deep scroll positions and storage shortcut targets.

Generate a response with auto-save off; verify it is absent from history until Save response is pressed. Reopen without Ollama, restart, check retention, then enable auto-save and repeat. Disable auto-save and verify retained records remain. Delete a test snapshot.

## v0.2.287 — catalog and download follow-up

- Confirm English-only catalog, aligned pack checkboxes, teal progress and retry of existing failed download. Actual remote transfer remains to be tested.
