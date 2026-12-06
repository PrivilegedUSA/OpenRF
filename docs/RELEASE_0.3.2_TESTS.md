# OpenRF v0.3.2 — Sidebar startup correction

Operator reported sidebar clicks stuck on Overview in v0.3.1. The permanent symptom was not reproduced in the isolated browser fixture; the delayed initial-page selection race was identified in the source. The runtime now uses a deterministic parser-ordered classic bridge generated from the same strict, feature-specific ES modules, with explicit export parity, no runtime eval, and a visible startup failure/queued-click guard. User-selected pages take precedence over delayed initial restoration. Static exposure remains explicit. Corrected the obsolete route count expectation (285 private exact routes after the terrain endpoint).

- Canonical workspace modules remain the source of truth. After editing them, run `python tools/build_frontend_runtime.py` and commit the generated runtime. Source and archive checks reject stale output.
- No Phase 2 changes, schema changes, auth weakening or new dependencies.
- Actual authenticated rendered browser smoke remains blocked by the local browser navigation policy; isolated fixtures use local assets and stub network calls and cannot establish Firefox/WSL behavior. GitHub CI and operator confirmation are required.

## Verification and operator update

- Operator subsequently confirmed refreshing v0.3.1 restored sidebar navigation. The original persistent symptom is not independently reproduced; this patch addresses the verified delayed-selection race and makes startup failures visible rather than asserting the refresh issue's cause.
- Isolated Chromium fixture: v0.3.1 returned from Hardware to Overview after a delayed map startup; v0.3.2 retained Hardware. Sixteen sidebar workspace checks passed with local assets and stubbed API responses.
- All 234 JavaScript suites passed across the main run and two corrected source-structure test reruns. 402 Python sources compiled; 15 release tests passed; 816 local documentation links checked; API inventory and HTTP-only security/asset preflight passed. Installed wheel verified 286 files, default and reduced startup/shutdown and credential rotation.
- Full Python run not confirmed complete at packaging; fresh CI, real rendered authenticated browser and operator smoke testing remain required.
