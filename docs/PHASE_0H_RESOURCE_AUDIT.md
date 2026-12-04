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

## v0.2.305: fixture ownership and regional worker recovery

- Eleven test modules previously used raw SQLite transaction contexts without closing the connection. Use `closing(...)` outside the original transaction context so commits/rollbacks are preserved. These are test-fixture corrections, not eleven production leaks.
- `mesh_history._connect` closes the handle when PRAGMA setup fails before ownership can transfer to the caller.
- `camera_jobs.ImportManager.start` clears the failed worker and running flag if thread construction/start fails, permitting another explicit import. Report only the exception class in status, with a stable client error. Status snapshots are deep copies under the original lock, rather than sharing mutable nested data.
- Three focused tests cover setup failure, failed thread launch followed by successful retry, and nested snapshot isolation. Existing regional job tests retain overlap and prior-data protection assertions.
- No change to source data, database schemas, cancellation semantics or physical hardware. Remaining manager shutdown ordering, bounded cancellation/join, error log redaction and any outstanding warnings require further 0H review. Deferred 0G gates remain open.

### Next 0H audit candidates (not changed in v0.2.305)

`TopographicJobs` and `TripMapJobs` currently launch daemon workers without retaining a thread handle and set their running state before launching. Their startup-failure recovery and cancellation ownership should be audited. `national_alpr.UpdateManager` and `national_traffic.UpdateManager` signal cancellation on close but do not join their workers; the regional manager does not currently have a close method. Any shutdown change must preserve atomic database publication and avoid waiting while holding a lock needed by the worker. Do not treat cancellation requests as confirmation that a network read or database operation has actually stopped.

Validation: v0.2.305 full Python run passed 1,034 tests with `ResourceWarning` explicitly enabled, emitting two unclosed SQLite warnings (late weather-recording tests; allocation origins unconfirmed). Previous v0.2.304 log contained 71 such warnings under its original warning configuration. This is not a controlled benchmark; no warning suppression and no claim of leak-free operation. See release test notes.

## v0.2.306: map and national camera worker lifecycles

- Topographic and trip-map managers retain worker handles, capture a per-job cancellation event, recover thread startup failures, deep-copy nested status, and reject new work after close. Cancellation and launch are synchronized by the manager guard. A still-live worker prevents a new launch even if its status is terminal.
- Map staging is checked for cancellation after validation and immediately before atomic no-overwrite publication. The original tile coverage rules remain unchanged (topographic can intentionally publish a labeled partial-coverage pack; trip packs require all tiles).
- Nationwide ALPR (online and uploaded) and traffic import managers recover launch failures, reject new work after close, and join outside the lock for up to one second per manager. An upload remains caller-owned if launch fails. ALPR decompression checks cancellation per copied block; all three national ingestion paths check cancellation again under the repository lock and before transaction commit, so a cancellation observed there rolls back replacement.
- Server shutdown requests cancellation and waits for each of these four managers, logging when a worker is still alive. This is cooperative, not forced termination: an in-flight blocking network read or SQLite call can exceed the wait. Cancellation racing the final atomic link/commit can lose to successful publication. The server may release other resources while a timed-out daemon is still alive; broader shutdown coordination, regional camera shutdown and remaining worker/diagnostic audits remain open. No claim of complete graceful shutdown.
- Seven focused regression tests exercise thread-launch failure, retry, blocked-worker close, nested status, final-tile cancellation, upload ownership and transaction rollback. The complete weather family ran without ResourceWarning, but the two warnings from the prior full run were not reproduced or traced; do not mark that audit complete.

## v0.2.307: regional worker and server cleanup

- Regional imports reject new jobs after close, retain worker ownership, check cancellation at provider progress boundaries and while processing, and check before/after transactional writes. Cancellation observed before commit rolls back the transaction; a cancellation racing commit may lose. The worker reports cancelled separately from failed; a blocked network call cannot be interrupted by the one-second join. Controlled area errors retain their actionable messages; unexpected provider/worker error text is not returned.
- Server shutdown is serialized and idempotent. Each initialized service receives a best-effort close in the existing dependency order; an individual exception does not stop subsequent cleanup. A failed startup closes initialized services and the socket; the recovery lock is registered only after successful acquisition. Unexpected HTTP handler exceptions and cleanup exceptions log their class, not arbitrary exception text/tracebacks. Other route-specific diagnostics are not audited by this change.
- Recovery lock is still released on shutdown even if a worker reports a timeout; such a worker may outlive the wait. Existing unbounded or independently bounded close methods and in-flight HTTP operations remain an audit target. This is not a complete graceful shutdown guarantee. No schema changes. Kiwix authentication and native validation deferred as before.

Validation: full ordinary run passed 1,047 tests, with two SQLite ResourceWarnings recurring in late weather recording. A separate allocation-traced run encountered subprocess/timing-sensitive test failures and was stopped; those tests passed without tracing. Targeted final run: 47 tests, no resource warnings. Full JavaScript run: 228 suites passed.

## v0.2.308: weather and mesh worker lifetime; recovery lock coordination

- WeatherRecorder rejects new sessions after close. Worker construction failures clear the active slot and record a failed session. A bounded join reports whether the thread is still alive; no join while holding the worker's lock. Failed final database writes cannot strand the active slot. Logs and unexpected sample failure messages contain exception class only, not arbitrary exception text. A failed final write may leave a historical session marked RUNNING/STOPPING until the existing startup recovery marks it interrupted; no successful terminal state is invented.
- MeshMonitor uses a bounded join, ignores explicit collection after stop, checks stop before maintenance/snapshot work and before recording snapshot results, and returns deep-copied status. A write already in progress may finish.
- SurvivalDownloads, coverage transfer Manager and SurveillanceSchedules now return actual thread join completion. Existing stop flags and bounded join durations retained.
- OpenRFHTTPServer preserves its best-effort cleanup order. Any close action returning False or raising is retained for explicit retry, while other actions are attempted and the listener closes. The recovery lock stays held in the process while known cleanup is incomplete; a strong reference prevents garbage collection from releasing it early. Subsequent server_close retries only unsuccessful actions; process exit also releases the OS advisory lock. Earlier shutdown regression tests now verify lock retention rather than unconditional release.
- This does not establish full graceful shutdown: untracked in-flight HTTP handlers and managers returning None despite live work can still bypass the completion signal; some close implementations may block acquiring their own locks or stopping subprocesses. A timed-out producer can still overlap its dependency's shutdown. The advisory lock only protects cooperating operations. The CLI does not automatically retry after a timeout; embedded callers must explicitly retry or terminate the owning process. No forced cancellation or hardware testing.
- Five new regression tests use isolated databases, real threads, failure injection and the actual recovery file lock. Two previously observed SQLite ResourceWarnings remain untraced; do not infer resolution from a warning-free focused run. Deferred 0G requirements remain unchanged.


## v0.2.309: HTTP request ownership and live preview cancellation

- Admission and request count are synchronized with shutdown. A slot is reserved before launching the request thread and released after the base handler's socket cleanup, or when thread launch fails. The listener closes and admission stops before a four-second condition wait. If admitted work remains active, service cleanup does not start and the recovery lock stays held. Explicit server_close retry can complete the drain and then use the existing per-manager cleanup sequence.
- A live surveillance preview registers its connected socket under the admission guard. Shutdown closes that stream transport to interrupt blocked writes, and sets a cancellation event observed by both standalone preview and shared USB relay. An unbuffered FFmpeg stdout pipe is polled with a 250 ms readiness wait so a silent camera need not prevent cancellation. The existing child termination/reaping path is retained. Shared USB preview subscriber cancellation does not stop the recording it observes. Other HTTP requests are not forcibly cancelled. A failed preview response header no longer leaks a semaphore slot.
- Six focused tests use actual loopback connections and a synthetic silent child process (not native camera hardware), real advisory locks, explicit fault injection and a synthetic shared USB relay. No runtime dependencies, authentication or schema changes.
- Limits: drain timeout is not a hard deadline for all shutdown actions. An ordinary blocked request may defer all service cleanup. The CLI currently exits after its close attempt; process exit releases the lock and may interrupt outstanding daemon work, and surviving subprocesses remain a risk on that path. An embedded caller must retry close. The separate guest server is not covered by private HTTP admission accounting. Other service close contracts and dependent-worker ordering still require review; native Kiwix and Electron/browser/hardware gates remain deferred. No claim of leak-free or fully graceful shutdown.


## v0.2.310: guest sessions and recording ownership

- Guest listener admission closes atomically with connection tracking; disconnect active transports and wait up to two seconds for guest workers before releasing their reader. Incomplete cleanup preserves session ownership and is retryable. Stop is serialized; the expiry monitor is joined outside its stop lock. A partially launched session remains owned by Sharing during cleanup. New sessions are rejected after manager close. Storage changes require completed guest shutdown. The UI reports stopping and clears credentials while allowing a Stop retry.
- RecordingManager retains child and relay ownership through stop, including wait or final database failures, and on refresh until the shared relay ends and database finalization succeeds. If USB relay construction fails after Popen, attempt to stop the child; preserve ownership if cleanup fails. Reject starts after close. Graceful SIGINT remains the first attempt, with the existing kill fallback and bounded child waits. Do not equate child exit with playable media.
- KiwixReader hides its address and retains a process reference if termination or reaping fails; close reports monitor completion. GuestZim retains its reader if close reports incomplete. LiveMotionService rejects starts after close and reports whether its active thread has ended. Server defers recorder cleanup when schedules or live motion close fails, retaining the recovery lock and retrying later. Independent managers still receive cleanup attempts.
- Limits: this is not a global shutdown deadline; manager locks, SQLite and native operations can block. Live-motion timers, schedule ownership, native child process trees and remaining hardware/other manager close contracts require additional review. CLI exit still may interrupt daemon work. Native Kiwix authentication, target browser/Electron/hardware validation and two prior untraced SQLite warnings remain open. No full Python run this patch; see test notes.


## v0.2.311: receiver worker and subprocess ownership

- RadioReceiver and its USB audio/live audio subclasses retain worker and child ownership when cleanup is incomplete. Explicit shutdown signals the child and joins the worker outside manager locks; if necessary, kill and wait with bounded individual waits. Do not call communicate or close pipes concurrently with a still-active reader. If a worker fails to launch, attempt immediate child cleanup and keep the busy slot if it cannot be confirmed. Normal completion also checks child exit and closes owned pipes before dropping the active slot. Shutdown discards pending audio.
- RTL-SDR and RTL-433 managers report incomplete close and retain active records for retry. Worker startup failures are reported without arbitrary exception text. Private process and thread handles are never persisted in SDR capture metadata. Cancelled captures cannot be promoted after cancellation has been observed at the final validation step. Do not label failed captures as valid evidence.
- Channel scan and APRS recover thread startup failures and report completion after their existing bounded joins. Server defers radio receiver cleanup if its channel scan producer reports incomplete close. The existing recovery lock retention and explicit retry behavior remain in place.
- Limits: waits are per operation, not a global shutdown deadline. The implementation controls owned direct children, not entire process trees. Some lock acquisitions and device/database operations remain blocking. An incomplete capture cleanup may leave its busy slot reserved until shutdown is retried or the owning process exits. CLI exit and physical receiver behavior remain unverified. Remaining mesh/native subprocess contracts, surveillance timer/schedule ownership, and the two intermittent SQLite warnings remain open. Native Kiwix authentication, Electron and real hardware validation remain deferred. No schema or login change.

## v0.2.312: mesh sessions and Bluetooth transfer cleanup

- Meshtastic and MeshCore serialize connection/disconnection operations, retain the bridge and port on failed cleanup, reject new sessions while stopping, and report completion to the server. Failed Meshtastic SDK close can retry without repeating successful subscription removal. MeshCore retains an unfinished startup bridge and pending asynchronous shutdown future; do not schedule a duplicate close while the first coroutine is pending. No RF action is initiated by cleanup tests.
- Reticulum retains its child and IPC pipe until termination is confirmed; reserves selected RNode ports even while stopping. Stop returns a retryable error on incomplete cleanup and the manager cannot restart after close. Failed process startup closes the pipe endpoints. The status retains `enabled` as a reservation signal during cleanup and adds `stopping`; the private command path denies new actions. The UI displays stopping and leaves the Stop action available.
- Bluetooth releases busy slots and the listener after worker start failure; tracks the accepted incoming connection so cancellation can interrupt it, checks cancellation before publishing received bytes or recording an outgoing acknowledgement, and waits for owned transfer threads outside the manager lock. Incomplete close retains worker references and returns False. No automatic transfer retries or new permissions.
- Server defers closing mesh managers while the mesh monitor reports incomplete shutdown; retry retains recovery lock and dependencies. Messaging status and controls distinguish STOPPING from a confirmed disconnected session, and Meshtastic's port stays reserved in the connections overview.
- Limits: SDK operations, lock acquisition and IPC sends can still block; no global shutdown deadline. Meshtastic SDK completion depends on the SDK close contract, and a constructor failing before returning a handle cannot always be recovered by its caller. Native Reticulum child descendants are not tracked, and no guarantee about partial OS process-launch failures. Bluetooth socket cancellation is cooperative and kernel/device behavior remains unverified. Physical mesh/Bluetooth hardware, native Kiwix authentication, Electron runtime, surveillance schedule ownership and intermittent SQLite allocation warnings remain open. Full Python suite not rerun; see release test notes.
