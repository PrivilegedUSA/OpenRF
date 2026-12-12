# OpenRF v0.3.118 — Phase 15E

Base v0.3.117. Optional browser-local interface appearance: OpenRF Classic (unchanged default), Daylight, High Contrast and Night Vision. See [platform plan](PLATFORM_IMPROVEMENTS.md).

## Validation

All eight isolated Python regression groups passed: 1,737 tests, 1,734 passed, three skipped, no failures or errors. All 311 JavaScript suites passed. The appearance regression covers initialization, switching, Classic reset, stored-value restoration, invalid preferences, blocked storage and no automatic actions. After the final CSS contrast adjustments, the focused appearance test passed again. The 581 Python source compilation and best-effort Python 3.11 grammar checks passed. Generated appearance CSS reproducibility and release history checks passed (1,470 local links). The original `app.css` and `surveillance.css` are byte-identical to v0.3.117.

Isolated Chromium fixtures used the actual application HTML, original stylesheets, optional stylesheet, core preference utility and appearance script. All four themes passed at 1280×800, 1920×1080 and 390×700, with no document-width overflow. Before initialization, after initialization and when switching back to Classic, sampled computed colors, backgrounds, borders and outlines matched the original stylesheet exactly. Five sampled text/background pairs (primary button, panel paragraph, theme selector, active sidebar button, root text) met 4.5:1 contrast in all three optional themes after adjustments. This is a limited sample, not an accessibility audit. Storage was simulated; real browser storage persistence, full authenticated browser operation, physical display readability, Windows installation, installed-wheel testing, coverage floors, GitHub CI and hardware acceptance remain unverified.

Synthetic upgrade rehearsal from v0.3.117 passed: 14 snapshot sections, six SQLite databases per stage and two verified restarts. Windows updater was not executed.

## Decisions and limitations

Classic never sets a theme attribute. Opt-in palettes apply scoped color overrides while preserving original layout and styles, selected map basemap and independent geographic marker and canvas rendering. Some specialized visualizations, external content and media remain unchanged or retain their own colors; not every module or color pair has been visually audited. Night Vision is a warm red palette, not a brightness controller or guaranteed dark-adaptation aid. No theme automation, data migration or network activity is introduced. Only an allowlisted appearance ID is saved in browser-local preferences. Storage failures apply the selection in memory only. The optional CSS is shipped pre-generated; regeneration requires developer-only tinycss2 1.5.1, not a runtime dependency. Next: 15F unified system self-test.

## Changed files

New appearance script, generated color overrides, developer generator, regression test and this validation record. Updated settings fragment, HTML shell and generated index, static resource allowlist, roadmap, platform plan, README, changelog, release index and release identifiers. Deterministic packaging and previous-file preservation checked separately before delivery.
