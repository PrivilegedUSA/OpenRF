# v0.2.264 release checks

Base: complete user-provided v0.2.263 release. Changes: `openrf/survival_library.py`, `openrf/server.py`, `openrf/static/survival-library.js`, `openrf/static/index.html`, `openrf/static/emergency-tabs.js`, new library unit/API tests and updated Emergency tab regression, CI and local preflight JS checks, docs/changelog/README and canonical release markers (Python, UI, weather header, Electron metadata and bundle format).

Run `python3 -m unittest discover -s tests -p 'test_survival_library*' -v`, `node tests/test_emergency_tabs_v140.js`, `node --check openrf/static/survival-library.js`, and `bash tools/test-openrf-linux.sh` in WSL. New targeted tests cover storage settings, persistence, missing/changed media, symlinks, replacement directory, pagination, confirmation and cross-origin guards, static asset serving, existing reference endpoint and unchanged media. Fixtures are not real ZIM or PDF contents. Manual UI testing in WSL and on actual Pi/external storage remains necessary. No content downloader or reader is implemented.

Build release with `python3 project/tools/build_release_zip.py --source-root . --output OpenRF-v0.2.264.zip` from extracted bundle root; the builder verifies manifest, CRC and ZIP32 compatibility. Do not include downloaded archives or state in the release.
