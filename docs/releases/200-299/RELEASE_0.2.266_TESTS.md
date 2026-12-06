# OpenRF v0.2.266 verification

Base: v0.2.265 complete release.

- Python compileall: passed.
- Survival Library, reader, catalog, HTTP tests: 22 passed.
- JavaScript regression files: all passed.
- Canonical release version regression: passed.
- Catalog network verification: not available (DNS resolution failed); OPDS fixtures used.
- WSL, physical Pi, browser visual checks and live ZIM reading: not verified.
- Full Python suite: not confirmed at packaging time.

Changed files: new survival_catalog.py and catalog tests; server.py, survival-library.js, index.html, existing HTTP test, release version files, README, CHANGELOG and Survival Library documentation. No archive content or dependency binaries included.
