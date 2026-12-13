# OpenRF v0.3.156 — Phase 19B

Initial [host-controlled movie night](CAMP_MOVIE_NIGHT.md) with local video candidates, explicitly published poll notice, read-only guest-board ballot tally, existing playlist selection and fullscreen controls. Native authenticated remote playback and per-person voting remain outstanding. Next 19C.

## Validation

- Input v0.3.155 manifest and CRC passed (1,880 archive entries).
- Focused movie poll syntax, bounds, session identity, duplicate post and title tests passed.

- All 341 JavaScript regression files passed.
- 12 focused Python tests and 16 subtests passed (frontend bootstrap, HTML, release history and existing guest board/moderation).
- 16 isolated Chromium viewport/theme checks passed with synthetic board responses and actual local WebM playback: public titles without filenames, ballot counting, host playlist selection, priority pause, session change refusal and clearing. Not actual HTTPS phone traffic or physical fullscreen testing.
- Synthetic upgrade from v0.3.155 preserved 14 data snapshot sections and six SQLite databases across two restarts.
- API inventory, generated HTML and version checks passed.

## Limits

No new mandatory dependencies, endpoints, database migration or persistent services. No guest service modifications. No claims of full Python regression, real phone voting, actual external display, Windows installation, GitHub CI or physical Raspberry Pi operation.
