# OpenRF v0.3.152 — Phase 18E

Initial experimental offline English speech recognition. See [offline speech guide](OFFLINE_SPEECH.md). Next 18F; Device Security remains after Phase 19.

## Validation

- Input v0.3.151 verified by the existing release verifier (1,855 entries; manifest and CRC checked). Source for the upgrade rehearsal extracted directly from that archive.
- All 34 focused and related Python tests and 635 subtests passed (speech adapter, router, bootstrap, static resources, release identifiers and history). The new five speech tests cover input bounds, explicit consent, auth/cross-origin gating, unavailable and busy states, timeout/failure/output limits, WAV arguments and cleanup using a disposable executable fixture. No installed speech engine/model was exercised.
- All 337 JavaScript regression files passed in the final run. Initial direct-fetch regression was corrected to use OpenRFCore.request; PCM resampling and encoding checks passed.
- All 16 isolated browser viewport/theme combinations passed on the final frontend (1280x800 touch and mouse, 1920x1080 desktop, 390x700 touch, four themes). Synthetic audio and fake API responses only; explicit capture, stop, local result, tab-exit clearing and late microphone permission cancellation checked.
- 639 Python source grammar checks, API inventory, generated shell, synchronized version markers and 1,749 local documentation links checked. Synthetic upgrade preserved 14 snapshot sections and six SQLite databases across two restarts. No database migrations or mandatory runtime dependencies. Two authenticated private API routes added.
- Existing release builder and source preservation checked for the cumulative bundle.

## Limitations

English only; no binary/model included, no automatic download, no actual model inference, no hardware microphone or accuracy validation. Trusted native CLI is not sandboxed; temporary files may touch disk, and abnormal termination may leave files behind. Browser ScriptProcessor is deprecated; AudioWorklet migration remains outstanding. End calls before recording; shared microphone arbitration not implemented. Clearing the browser does not cancel already submitted inference (90-second timeout). No persistent audio or transcript history, no command execution, no guest access. Full Python regression, full authenticated browser acceptance, actual disconnected operation, Windows installation, GitHub CI, independent security review and physical hardware/Raspberry Pi performance remain outstanding.

Changed files: new offline_speech.py, offline-speech.js, private system routes and body cap, new Python/JS regressions and isolated browser checker, Hardware HTML and generated shell, static allowlist/bootstrap order, generated API inventory, route-count regression, version identifiers, README, documentation index, changelog, roadmap, expansion plan, release index and offline speech guide.
