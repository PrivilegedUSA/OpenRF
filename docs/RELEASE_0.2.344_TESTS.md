# OpenRF v0.2.344 — Phase 0P-C native Kiwix isolation

Baseline: cumulative v0.2.343. Third of eight [external review remediation](PHASE_0P_EXTERNAL_REVIEW.md) implementation batches.

## Changes

- `openrf/kiwix_isolation.py`: Linux Landlock ABI 4+ probe and fail-closed ruleset application, restricted runtime/selected archive reads, filesystem mutation denial for handled operations, TCP bind to selected port and no outbound TCP connect, core/file-descriptor limits, pipe-based owner supervision. Architecture-specific syscall numbers restricted to x86_64, aarch64 and armv7l; only x86_64 lifecycle tested.
- `openrf/survival_kiwix.py`: private HOME/cwd, verified indexed read-only descriptor and basename-preserving alias, ctime in archive revision, conservative IPv6 procfs fallback, status and policy gate. Native Kiwix must still be considered unauthenticated loopback. Old saved-location fingerprints intentionally fail validation rather than accept a weaker revision; records are not deleted.
- `openrf/survival_guest_zim.py`, `openrf/survival_sharing.py`: disable native guest rendering by default, experimental opt-in requires available and successfully applied Landlock; trusted-local compatibility mode never grants guest access. Original attachment downloads unaffected. Existing content/navigation regression fixtures explicitly use trusted Python test doubles, not a claim of kernel isolation.
- Native reader iframe: remove scripts/forms from sandbox; native interactive viewer may not function unchanged. Separate origin remains. Local UI reports policy reason.
- Docs, synchronized version and generated HTML updated; no schema, routes or mandatory dependency changes.

## Evidence

- 162 Survival Library tests passed with resource warnings enabled. The existing reader fixture now opens the descriptor alias and checks the ZIM magic; two relevant reader tests reran after that final fixture change.
- Seven new isolation regression tests: six passed and one skipped because Landlock ABI 4 is unavailable (local syscall returned ENOSYS). Tests cover default and opt-in policy, fail-before-launch, IPv6 error discrimination, absent tcp6 with/without disabled-IPv6 evidence, restored-mtime ctime detection, real parent SIGKILL and listener cleanup. Conditional real-kernel test checks archive reads, denied private file access, denied outbound TCP and allowed selected bind; not executed locally. One additional guest default-policy regression is included in the 162 Survival tests. Real subprocesses are Python fixtures rather than native Kiwix.
- 12 release regression tests, all 231 JavaScript regression suites, 393 Python source checks, release identifier sync, API route inventory and HTTP-only authentication/map-asset preflight passed. Full Python, coverage, rendered Chromium and pinned Ruff/mypy were not rerun. No ResourceWarnings in the targeted logs.

## Limitations and acceptance gates

Landlock is not a complete process or network sandbox. Allowed runtime trees must not contain private data. UDP, UNIX sockets, binding address, unhandled kernel resources, same-UID interference and escaped descendants remain outside these guarantees. Explicit trusted-local mode provides no filesystem or TCP isolation. Native browser passive external resources and direct loopback auth remain open. Native ZIM parsing, actual ruleset enforcement, Pi/WSL compatibility, real Kiwix filename behavior and native frame usability are not established. Guest native rendering stays off by default. This batch is implementation delivered, not fully validated isolation. See [current library policy](SURVIVAL_LIBRARY.md#phase-0p-c-v02344-native-reader-isolation-and-lifecycle). The proposed foundation milestone remains subject to CI and operator acceptance.
