# OpenRF v0.3.188 — CI TLS typing correction

The owner-provided v0.3.187 developer-quality log reports five strict mypy errors in `openrf/survival_tls.py`. Both callers of `_context` supply `Path` objects and the helper returns an SSL context and certificate fingerprint. Annotate that existing contract as `(cert: Path, key: Path) -> tuple[ssl.SSLContext, str]`. No change to TLS policy, certificate generation, certificate validation, persistence, authorization or dependencies. Keep the pinned quality tools and strict mypy configuration intact. H1 remains next.

## Validation and reproduction

- `PYTHONPATH=tests:. python -m unittest -q test_survival_tls_v277 test_guest_pairing_v167 test_guest_security_v168 test_guest_recovery_v169 test_dev_quality_v349`: 20 tests passed on Python 3.13, including actual local HTTPS tests. An existing SQLite unclosed-connection ResourceWarning occurred. Quality-gate unit tests simulate development tools; they do not execute mypy or Ruff.
- Checked the helper's runtime type hints and compared its source AST with v0.3.187 after removing the new annotations: identical.
- `PYTHONPATH=tests:. python -m unittest -q test_release_versions_v175`: one test passed.
- `python tools/check_project_sources.py`: 694 Python sources and Python 3.11 grammar checks passed; package metadata checked.
- `python tools/check_api_inventory.py`, `python tools/check_feature_completion.py`, `python tools/sync_release_version.py --check`: passed.
- `python tools/check_dev_quality.py`: blocked by missing pinned Ruff; installing `requirements-dev.txt` in a separate temporary venv failed because no matching distribution was available from the environment's package source. The actual pinned mypy and Ruff checks remain unverified; the correction addresses the reported errors by inspection, not by a confirmed mypy pass. Reproduce in the existing GitHub developer-quality job with pinned tools installed.
- Release history and complete archive build/verification are checked before distribution. No full Python/JavaScript suite rerun for this annotation-only change, no new coverage measurement, Windows installation, physical hardware or GitHub acceptance verified.
