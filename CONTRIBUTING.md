# Contributing to OpenRF

OpenRF is an offline-first Linux/Raspberry Pi project. Start with [README](README.md), [roadmap](ROADMAP.md), [architecture](docs/ARCHITECTURE.md) and [developer guide](docs/DEVELOPMENT.md). The scoped v0.3.0 foundation milestone closes the planned Phase 0 and Phase 0P development batches. Phase 1B resumes expansion in v0.3.1, one subphase at a time; coordinate features with the roadmap and retain security, regression and release gates as normal development practice.

## Workflow

1. Work in a clean source checkout or development branch, not a live field-data directory. Keep private databases, credentials, signing keys, downloaded libraries and personal records out of Git and bundles. Never post real tokens, coordinates, message content or radio recordings in an issue.
2. Describe the problem, expected behavior, exact OpenRF version, OS/Python/browser versions, optional components and whether hardware was actually connected. Include a minimal sanitized reproduction and distinguish software fixtures from physical measurements.
3. Make a scoped change with regression tests. Preserve local authentication, response security, receiver/transmit interlocks, existing data, UI behavior and cumulative update format. Use stdlib-first code and no new mandatory dependency without review.
4. Run the shared preflight and release checks in the [developer guide](docs/DEVELOPMENT.md). Record exact results and limitations. Never claim a GitHub push or passing test validates hardware.
5. Submit a reviewable diff with rationale, tests, migration impact, affected licenses and follow-up work. Do not publish datasets or third-party binaries without checking their specific redistribution terms. Contributions to original code follow the project's [GPL-3.0-or-later license](LICENSE); do not submit material you lack permission to contribute.

For suspected security issues avoid public exploit details or private evidence; contact the maintainer through the project's repository contact channels and agree on a safe disclosure method. No private security reporting endpoint or guaranteed response time is asserted here.

### Static files and rendering

Register new public UI files explicitly in `openrf/static/resource-manifest.json`; keep the bootstrap script order and module graph tests current. Never register private runtime data or discover public files by directory extension alone. Prefer DOM text and property assignment; `OpenRFCore.html` escapes text and quoted non-URL attributes only. Review any new markup sink and update the reviewed count guard only after checking its data contexts. See [rendering and resource audit](docs/RELEASE_0.2.348_TESTS.md).

### Incremental quality checks

Run the pinned developer quality launcher and branch-coverage gate described in [developer setup](docs/DEVELOPMENT.md). Keep the strict mypy and broader Ruff scope synchronized through `pyproject.toml`. New security-critical code should have explicit input/output contracts and fault-path regressions. Do not lower an existing coverage floor or suppress lint/type diagnostics just to pass CI.

## Release history

Add the current release record under `docs/` and a changelog entry at the top of the recent-release section. Run `python tools/check_release_history.py --write` and commit the regenerated [validation index](docs/releases/README.md). Do not rewrite or deduplicate historical changelog entries. The archive parts preserve their original order, including branch overlaps. Keep builds, coverage outputs and private data outside managed source.
