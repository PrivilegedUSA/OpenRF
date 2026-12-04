# OpenRF HTML source fragments

These are canonical editable markup, not additional runtime pages. The sequence in `order.json` concatenates the opening shell, 20 existing pages, and closing shell to recreate `openrf/static/index.html` without network calls or third-party tools. Keep the page order and script initialization sequence unless a tested migration requires otherwise.

After changes, run `python3 tools/build_frontend_html.py` from `project/` and commit both the fragments and generated index. The generated file is included in each complete release, so end users need no frontend build. Check freshness with `python3 tools/build_frontend_html.py --check`. During version bumps, update the canonical fragments and regenerate rather than editing the generated index directly.
