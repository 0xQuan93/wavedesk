# Verification — 2026-09-17

Verified locally on Linux with Python 3.14.7 and headless Chromium:

- All 14 standard-library backend tests passed, including live loopback HTTP requests, static routes, Host/Origin protection, stale cache retention, optional AI failure, and deterministic recap/draft generation.
- `python server.py --check` passed without networking; `node --check web/app.js` passed.
- Started on a separate test port (18994), checked `/health`, and stopped with Ctrl+C (exit 0). The original Omarchy service was not changed.
- Rendered the browser interface at 720×1000 and 390×844. The compact page loaded public battle/event rows and CoinGecko prices with no horizontal clipping observed.

Not verified: actual Windows/macOS execution, native desktop wrappers, browser shortcut creation, interactive coin-search/tab/draft clicks, or a real model-generated recap in this standalone app. Recap tests use deterministic responses. Cross-platform CI is configured but has not run remotely. Public API availability and model performance can vary.
