# OpenRF v0.3.9 — Authenticated browser smoke correction

Correct the reported GitHub Playwright failure in the v0.3.8 journal media test. The log reached authenticated shell and local asset checks and successful journal writes, then `wait_for_function` failed at the decoded image assertion because the application's CSP forbids `unsafe-eval`. This is a test-runner failure, not evidence that image decoding or the journal API failed. Use Playwright's retrying locator property assertion for the actual natural width, and move all other polling to separate bounded runner-side evaluations. Existing predicates, mutation restrictions, inline-script CSP check and renderer checks are retained. Runtime security policy is unchanged. No new features, routes, schema, dependencies or Phase 3 work.

## Validation

- Three new unit tests passed: delayed predicate, timeout/error propagation, no in-document polling and preserved image/CSP assertions.
- Isolated real Chromium with a strict CSP and a delayed 1-pixel image reproduced the exact original `EvalError`. The locator property assertion and delayed runner-side polling passed; injected inline script remained blocked. This was an isolated fixture, not the complete authenticated smoke run.
- All 238 JavaScript suites, 411 Python source checks, 15 release tests, API inventory, 278-record history and 847 local links passed. Authenticated HTTP and offline map contracts passed. Full authenticated Chromium retry blocked at initial navigation by local administrator policy (`ERR_BLOCKED_BY_ADMINISTRATOR`); GitHub CI must validate the entire rendered flow. Full Python regression and coverage/lint/type checks not repeated for this test-only correction. Previous v0.3.8 run had 1,262 passes and one Landlock-dependent skip.
