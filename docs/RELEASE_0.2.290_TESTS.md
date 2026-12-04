# OpenRF v0.2.290 — reconciliation validation

This development release merges the later v0.2.289 library branch with the separate v0.2.280 architecture branch, using v0.2.268 as common ancestor. See BRANCH_RECONCILIATION.md for merge decisions. Phase 0E remains active.

## Measured results

- Full Python suite: 1,002 tests executed; 999 passed initially, with three failures caused by the superseded library route-count assertion and stale weather version marker. Both were corrected. Targeted reruns passed all four domain-extraction, one release-version and eleven weather tests. The complete Python suite was not rerun after those corrections.
- Final full JavaScript run: 220 suites passed, zero failed. The only subsequent JavaScript edit updates the weather source's version comment.
- Targeted Survival Library Python suite: 129 tests passed before the complete run.
- Generated HTML consistency, Python compilation, shell syntax, JavaScript/module syntax and route registry checks passed. The native module graph test verified 214 exports and nine event registration groups.
- Merged file inventory contains all source paths from both inputs. The offline map database is byte-identical in all three inputs and the merged tree.
- Native Kiwix archive download/reader, Ollama, Kolibri, physical hardware, actual browser startup, Windows installation/updater and GitHub CI were not exercised. Existing SQLite ResourceWarnings remain for Phase 0H. No installation or GitHub push is implied.

## Reproduce in WSL

From the installed project root:

```bash
python3 -m unittest discover -s tests -q
for f in tests/*.js; do node "$f" || exit 1; done
python3 tools/build_frontend_html.py --check
bash tools/test-openrf-linux.sh
```

Keep both input bundles until local installation and smoke testing confirm the reconciled release. Do not install the older, overlapping-number architecture-only ZIPs over this baseline.
