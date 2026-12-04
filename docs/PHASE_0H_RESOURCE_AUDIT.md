# Phase 0H — thread safety and resource lifetime

## v0.2.304: SQLite ownership, first batch

SQLite's connection context manager commits or rolls back a transaction; it does not close the handle. Explicit closure is required, independent of garbage collection. No new database format or dependency is introduced.

| Module | Ownership change |
|---|---|
| offline_maps.py | Three read-only scopes use closing; no live cursor escapes. |
| map_areas.py | Source and staging handles close before publication or unlink; retain destination transaction and explicit commit. |
| weather.py | Protect post-connect row factory and PRAGMA setup with existing finally. |
| mesh.py | Protect history permission setup with existing finally. |
| reticulum_history.py | Close on initialization exceptions before ownership transfers to caller. |
| emergency_backup.py | Close source if memory connection creation fails, and guarantee source close even if memory cleanup fails. |

Existing SQLite stores that already use finally/closing retain their current semantics. The regression tests deliberately retain connection objects and assert they reject SQL after scope exit; fault injection tests preserve the original exception. Tests use private temporary files and synthetic map data, not user data. No broad exception suppression or warning filters.

## Remaining 0H review

- Audit remaining SQLite usage (including tooling and test fixtures) and warning origins, not just successful application transactions.
- Inspect background job concurrency, locks, cancellation and shutdown ordering, including media and subprocess lifetimes.
- Review error reporting and log redaction without changing API contracts or exposing credentials/private data.
- Add focused concurrency and failure-injection regression tests and confirm final test results. Do not mark 0H complete yet.

## Deferred 0G items

Native Kiwix authentication, actual native Electron/browser security checks, and stronger native-service isolation remain open; approved transition to 0H does not imply these are solved. See PHASE_0G_SECURITY.md. Keep the default admin authentication and optional hardened native-reader launch policy unchanged.
