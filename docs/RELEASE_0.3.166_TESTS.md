# OpenRF v0.3.166 — Feature Completion B

Initial owner bootstrap, recovery and persistent authentication protection. See the [security guide](DEVICE_SECURITY_PLAN.md) and [completion register](FEATURE_COMPLETION_AUDIT.md). No new mandatory dependency or application database migration. Existing normal CLI, Open mode, developer-token access and restricted profiles remain supported. Guest listener untouched.

## Local checks

- Baseline v0.3.165 archive verified: 1,917 entries, SHA-256 `bc435cc3fde5694e035186fb9fe0c9cdbacf78eb81945b0142ac5e791498878d`.
- Four new bootstrap tests passed: real HTTP provisioning with explicit code, frame/origin rejection, CSRF rotation and replay rejection, private API denial before sign-in, saved name and password, persistent PIN cooldown across restart, owner-password reauthorization throttling, expiry and recovery, crash-reserved attempts, restricted successes not erasing another account's failures, private-file validation, and terminal prompt retry. Run `python3 -m unittest discover -s tests -p 'test_browser_bootstrap_v166.py'`.
- 344 JavaScript regression files passed. No shipped JavaScript behavior changed except synchronized version identifiers. 40 existing related security and audit tests passed after final implementation changes (44 including new bootstrap tests). Three isolated Chromium setup-page viewport checks passed at 1280×800, 1920×1080 and 390×844; not a real-browser authenticated flow.
- Actual local Linux PTY/HTTP rehearsal using disposable HOME/database/port: explicit browser bootstrap, normal restart and saved credential, rejection of provisioning on an existing owner, startup refusal on corrupt attempt ledger, explicit recovery including retry on invalid password, new credential accepted and old credential rejected. No real user credentials involved.
- Synthetic upgrade using actual v0.3.165 source preserved 14 snapshot sections and six databases across two verified restarts. Python 3.11 grammar and compilation, route inventory, completion register, and version checks passed.

## Changed implementation

`openrf/browser_bootstrap.py`, `openrf/server.py`, `openrf/browser_password.py`, `openrf/browser_policy.py`, `openrf/browser_sessions.py`, `openrf/local_auth.py`; new `tests/test_browser_bootstrap_v166.py`; documentation, audit generator/register and synchronized release identifiers. Owner password/PIN verifier replacement and mode save use atomic private writes with fsync; persistent attempt state is reserved before verification. A successful restricted login does not erase accumulated failures in the aggregate restricted lane. No secret is logged by HTTP requests or stored in the ledger. The explicitly requested one-time setup code is displayed only on the local terminal at launch.

## Limits

The graphical setup is explicit and local OS-owner-authorized, not a kiosk first-boot installer; a terminal is still required once for the setup code or for offline recovery. Local OS processes, developer tokens and the OS clock are trusted. Password/PIN verifiers remain vulnerable to offline guesses if copied; a low-entropy PIN is not a substitute for a strong password. Deliberate bad attempts can cause temporary denial of login, especially on the shared restricted lane. Clock/filesystem rollback is not covered. Persistent protection is enabled in the normal CLI; programmatic test servers may opt into it explicitly. No physical screen/backlight, secure boot, disk encryption, native mobile, full authenticated graphical/browser acceptance, full Python regression, independent security review, Windows installation or GitHub CI verification is claimed. Next C: isolated guest service, identities and pairing, with B residual acceptance gates carried forward.
