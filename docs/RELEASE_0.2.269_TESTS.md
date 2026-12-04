# v0.2.269 validation

- `python -m compileall -q openrf`
- `python -m unittest discover -s tests`
- `node tests/test_field_toolkit_v269.js`
- `for f in tests/*.js; do node "$f"; done`
- Verify bundle with the existing `tools/build_release_zip.py`.

Targeted checks passed: 65 counted calculation/validation assertions plus additional solar, lunar and UI structure checks; local HTTP asset test; Python source compilation; 204 JavaScript suites. Full Python run: 885 of 886 tests passed; the one failure was a local/CI JavaScript syntax-list mismatch. The local launcher was corrected and all three preflight tests passed on rerun. The entire Python suite was not rerun after the correction. Browser automation could not navigate to the test server because the Chromium environment blocked loopback navigation (ERR_BLOCKED_BY_ADMINISTRATOR). Full browser layout and physical Raspberry Pi verification remain required. Existing Kiwix issue is not resolved by this release.

Manual test: open Field Toolkit, change tabs and calculators, enter 12 V / 10 Ah / 8 W / 80% usable / 90% efficiency and expect 10.8 hours. Verify invalid inputs display errors, changing inputs clears previous results, refreshing restores active tab, and Survival Library remains unchanged. Solar times are approximations and require correct local UTC offset. Hardware compass, live GNSS and terrain integration are not included.
