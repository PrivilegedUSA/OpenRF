# OpenRF v0.3.76 — Phase 12B

Baseline v0.3.75. Add optional PM2.5, PM10, measured CO₂ and pressure UI via existing weather lifecycle, manual measurements, CSV, history and comparison. Nullable migration; peer sensor v1 preserved, extended records excluded. No new routes, dependencies, automatic collection or safety certification. USB/solar and RoamRF roadmap additions only.

Changed: weather.py, weather_serial.py, device_sensors.py, drivers/expansion.py, static/weather.js, page-weather and page-settings HTML fragments, generated assets and release identifiers, test_environment_v376.py, test_weather_frontend_v168.js, roadmap, changelog, README and Phase 12 guide.

Manual smoke: Weather Station → Stations & Sensors; create disposable station and enter actual measurements or explicitly labeled test data. Inspect Dashboard, History and CSV. Verify legacy records intact and missing data blank. On authorized compatible USB hardware select port, Probe, Read and review age/units, save selected candidate. Physical sensor/firmware, WSL passthrough, calibration, rendered browser, Windows installer and GitHub CI validation pending.

Initial validation: three focused Python tests and expanded weather JavaScript test passed.

Final scoped validation: 130 focused Python tests passed (93 environmental/weather, hardware and peer exchange tests plus 37 router, request boundary and release tests). All 280 JavaScript suites passed; expanded weather serial-preview assertion passed on a further rerun. Shell and JS syntax, 514 Python source compilation and best-effort Python 3.11 grammar, generated frontend, release identifiers, route inventory and release history checks passed. Installed wheel verified 337 package files byte-for-byte and authenticated startup, shutdown and local credential handling. Full Python suite was started but not completed within this session; no full-regression pass claimed. Pinned Ruff/mypy, native air-quality sensor firmware and hardware, rendered browser, Windows/WSL installer and GitHub CI were not verified.
