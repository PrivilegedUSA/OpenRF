# OpenRF v0.2.285 — local static routing fix

Base: complete v0.2.284 release. The new Survival Library navigation script was referenced in index.html but omitted from the HTTP server's explicit static allowlist; the four views and Manage models shortcut consequently did not initialize in the installed app. Added the exact script route, preserving the allowlist. Added a regression that requests all local JS/CSS references from the real HTTP server and confirms an unknown script still returns 404.

Checks: 112 Survival Library Python tests including HTTP asset coverage passed; Survival Library JS tests and release version/packaging checks run separately. Full app Chromium navigation was attempted but blocked by the container browser's administrative policy. Prior isolated navigation test passes; real WSL browser navigation and Ollama inference still require user verification. No automatic model download or change to data locations.
