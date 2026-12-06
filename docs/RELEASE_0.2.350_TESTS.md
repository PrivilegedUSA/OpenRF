# OpenRF v0.2.350 — Phase 0P-H validation record

Repository history organization and release hygiene only. No runtime feature, API, schema, policy or dependency changes other than release version markers.

## Changes and preservation

- Relocate 237 historical release validation records (before v0.2.320) into four patch-range directories; retain 31 recent validation records at their original location. The generated index includes 268 records. All 237 relocated records match the previous content after normalizing relative links and documented path references. Older external bookmarks to moved documents require the index.
- Split 304 old changelog entries into six linked archive documents, retaining their original sequence, including duplicate version headings from merged branches. All 334 previous changelog sections compare equal after normalizing link paths. The historical README content is unchanged except updated links/path references. The main changelog shrank from 371,494 to 22,106 bytes.
- Preserve the expansion roadmap and all 45 archived Android files byte-for-byte; no other prior managed file was removed. Five changed files under `openrf/` differ only by the release marker.
- Add `tools/check_release_history.py` to shared preflight and staged release validation; require current version record, stable historical counts, correct archive layout, generated index and simple inline relative Markdown destination checks. Complete ZIP validation also requires the regional MBTiles asset and indexed archived records/changelog parts. Fixed historical counts are intentional guardrails for this migration; later archival changes must deliberately update them and retain history. The link checker does not validate remote links, anchors, or arbitrary Markdown syntax.
- Expand case-insensitive generated-output exclusions/rejections in `tools/build_release_zip.py` for coverage outputs, known test caches, Python wheels, generated Android/Debian installers, desktop metadata and existing build directories. Preserve existing reserved-path/credential restrictions; this is not a complete secret scanner. Add `tests/test_release_history_v350.py`.

## Completed local checks

| Check | Result |
|---|---|
| Three new history and generated-output regression tests | Pass |
| Release/version/hardening regression groups | 15 tests pass |
| Historical inventory negative fixtures (separate check) | Reject omitted indexed record, duplicate index entry and missing changelog heading |
| Documentation destinations | 804 local links verified |
| Source checks | 400 Python files compile and pass best-effort Python 3.11 grammar; generated HTML and synchronized release identifiers verified; API inventory pass |
| JavaScript regression suites | 232 pass |
| HTTP-only browser/security/offline map preflight | 12 checks pass; no rendered validation |
| Installed wheel | 284 package files verified, default/reduced profile startup, authentication, collision/recovery and shutdown checks pass |
| Populated-data synthetic upgrade | v0.2.349 to v0.2.350; 14 snapshot sections, six databases per stage, two verified restarts |
| Isolated performance benchmark contract | Pass; no timing or Pi performance claim |
| Deterministic complete ZIP staging/verification | Pass |
| Pinned Ruff/mypy | Not run: pinned Ruff and mypy unavailable; CI required |
| Rendered Playwright Chromium | Attempt failed to launch: pinned Chromium executable missing; CI required |

The original independent review is tracked in [Phase 0P](PHASE_0P_EXTERNAL_REVIEW.md), with final acceptance requirements in the [consolidated report](PHASE_0P_ACCEPTANCE.md). Windows updater execution/rollback/deletion, real Kiwix isolation, real hotspot, native installers and target hardware remain unverified. No public release approval is implied. Full regression and coverage results are recorded below.

## Full regression and coverage

The local coverage-instrumented Python suite ran 1,240 tests in 211.724 seconds: 1,239 passed, one Landlock-dependent test skipped, no failures or errors. All eight combined statement/branch coverage requirements passed:

| Gate | Measured | Minimum |
|---|---:|---:|
| Overall backend | 84.21% | 80% |
| Local authentication | 97.98% | 90% |
| HTTP response security | 100% | 95% |
| Database recovery | 86.49% | 75% |
| Receiver lifecycle | 89.61% | 85% |
| API router | 100% | 95% |
| Request validation | 100% | 90% |
| Static resources | 93.02% | 90% |

The separately completed 232 JavaScript suites, targeted checks and local package/upgrade validation are recorded above. These results are from the local environment, not GitHub Actions or physical hardware. Only documentation and release evidence changed after regression discovery began; final source/ZIP checks repeated after recording results.
