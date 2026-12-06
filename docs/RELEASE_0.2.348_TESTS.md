# v0.2.348 — Phase 0P-F: rendering and static resources

Baseline: complete v0.2.347 bundle. This patch preserves the explicit resource boundary; it deliberately does **not** publish every file with a supported extension. The reviewed JSON registry is not itself served. `static_resources.py` validates exact URL-to-file mapping, duplicate names, path components, aliases, MIME types and cache policy. Descriptor-relative opens reject symlinks below the configured resource root and nonregular files; the configured root and its ancestors must be trusted application installation paths. The two MapLibre installed-runtime names are still explicit, preferred over the bundled runtime when readable. An unavailable or unsafe override falls back to the bundled asset; failure of both returns 503. This is not integrity/signature verification of local assets or a defense against an attacker already able to modify the installation or hard-link a private file into it.

## Rendering audit

Review scope: first-party JS and MJS directly under `openrf/static`, excluding bundled vendor code, not a comprehensive browser penetration test. The v0.2.347 inventory contained 54 `innerHTML` assignment sites in 18 files, one `insertAdjacentHTML`, and two MapLibre `setHTML` calls. The following records the disposition by file. Existing markup assembled from fixed strings, numeric transformations and escaped text remains where replacing it wholesale risks UI regressions.

| Files | Review / disposition |
|---|---|
| application-shell-workspace, map-location-workspace, emergency-tabs, reticulum-tabs | Fixed literal controls and icon markup; retain. |
| navigation-follow-workspace, road-planning-workspace, events-guidance | Escape turn instructions; distances rendered through numeric formatting. Retain composed lists. |
| destination-map-workspace | Finite/projected numeric SVG geometry, fixed classes and alternate choice; escape saved destination ID attributes in addition to names. |
| investigations-workspace | Escape saved record/session IDs, count fields and formatted measurements as defense in depth. Nested fragments use fixed markup, escaped data and numeric conversions. |
| wireless-results, scan-capture-workspace | Escape network/device names and addresses, security metadata and formatted values. Harden previously raw formatted Wi-Fi measurements. |
| waypoint-workspace | Replace selector markup with DOM options and textContent; escape waypoint ID attributes and label. |
| hardware-workspace | Migrate readiness and manager rows to escape-by-default `OpenRFCore.html` templates; other rows already escape device data. |
| history-workspace | Escape raw count/frequency values in chart and comparison templates. Generated numeric SVG coordinates and nested escaped rows retained. |
| survey-workspace | Escape reported accuracy in sample rows; replace append-HTML sink with a textContent paragraph. Marker color comes from application palette, numeric graph coordinates from survey engine; keep generated SVG and escaped fragments. |
| offline-trails, field-breadcrumbs | Escape IDs and counts in addition to names, source labels, timestamps; distance formatter and mode labels produce fixed/numeric text. |
| surveillance | Fixed icon paths and control fragments; camera labels/host/status escaped, dynamic wall labels assigned through DOM. |
| vector-map-renderer | Two MapLibre popup templates use escaped site/waypoint properties. Retain pending future DOM popup migration. |

The shared `html` tagged template escapes each interpolation with no raw-fragment bypass. It is intended **only** for text and quoted non-URL attributes in source-controlled templates; it is not a sanitizer for URL schemes, inline styles, scripts, arbitrary HTML or unquoted attributes. Prefer `textContent`, DOM properties and `createElement` for new UI. Do not insert user-supplied HTML through this helper. Existing nested markup is still manually composed and requires contextual review when edited. A count-based regression guard detects additional direct markup sinks by file; it is not a parser or proof of XSS safety.

## Validation

- Five static resource regression tests: complete startup graph and real HTTP response for all 121 registrations (including MIME, cache and auth); duplicate/unsafe registrations; file/directory symlinks and FIFO rejection; unregistered files and encoded/traversal URLs; installed MapLibre precedence and unsafe override fallback.
- Correct stale Python bootstrap test from previous patch to traverse the event facade's nine indirect dependencies, verify versions and exercise their actual HTTP responses. Both bootstrap tests passed. Frontend asset test passed.
- 232 JS suites passed including actual hardware template and waypoint selector malicious-text fixtures; older source assertion migrated to the new helper and behavior tested separately.
- 13 local auth tests passed; API inventory, 397 Python source checks, 12 HTTP-only preflight checks and clean installed wheel (284 package files) passed. No rendered browser test; pinned Ruff/mypy, coverage, full Python regression against final source and real hardware remain unverified. A full test invocation was interrupted by the execution environment; do not infer a clean result from partial output.
- Preserve original expansion roadmap, Android archive, routes, database schema and mandatory dependency policy. No new user feature. Version markers synchronized and cumulative archive verified before delivery.
