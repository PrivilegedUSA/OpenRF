# v0.2.283 — clean replacement for v0.2.282

Fixes accidental generated `openrf/__pycache__/server.cpython-313.pyc` in the preceding ZIP. Built with tools/build_release_zip.py instead of a raw recursive zip. Restores historical v0.2.281 notes, corrects indexed-library card nesting, auto-selects a single installed model and reports an empty question. No changes to library data or dependencies.

Verified: five release builder/version tests, AI frontend, model-manager frontend and reference text-index frontend regressions, HTML panel nesting, manifest and ZIP CRC, generated cache exclusion and prior source file preservation. Live WSL updater, actual Ollama inference and complete regression suite not verified.
