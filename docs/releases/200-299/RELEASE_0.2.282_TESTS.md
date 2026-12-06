# OpenRF v0.2.282 — targeted checks

Scope: Survival Library layout/UX pass only.

Changed files:
- `openrf/static/index.html`
- `openrf/static/app.css`
- `openrf/static/survival-ai.js`
- version markers / release notes

Checks completed:
- `node --check openrf/static/survival-ai.js`
- `node --check openrf/static/survival-library.js`
- `python -m py_compile openrf/server.py`

Manual intent:
- AI assistant now appears near the top of Survival Library without expanding an accordion.
- Built-in handbook moved lower and collapsed by default.
- Indexed file search/filter/results wrapped in a dedicated card.
- Additional vertical spacing added between cards and button rows.
- AI answer output now shows a visible placeholder, working status, clearer error text and scrolls into view on search/ask actions.

Not verified in this container:
- Live browser visual pass
- End-to-end local Ollama inference
- Real Kiwix or Kolibri device workflow
