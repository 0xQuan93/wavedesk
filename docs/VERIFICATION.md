# Verification — 2026-12-17

Verified locally on Linux with Python 3.12.3:

- All 18 standard-library backend tests passed, including live loopback HTTP requests, static routes, Host/Origin protection, stale cache retention, classified upstream errors, shorter failure retry TTL, search/prices stale envelopes, optional AI failure, and deterministic recap/draft generation.
- `python3 server.py --check` passed without networking; `node --check web/app.js` passed.
- Started on a separate test port, checked `/health`, and stopped cleanly (exit 0).

Earlier (2026-09-17) on Linux with Python 3.14.7 and headless Chromium: browser interface rendered at 720×1000 and 390×844 with public battle/event rows and CoinGecko prices; no horizontal clipping observed.

Not verified: actual Windows/macOS execution, native desktop wrappers, browser shortcut creation, interactive coin-search/tab/draft clicks, or a real model-generated recap in this standalone app. Recap tests use deterministic responses. Public API availability and model performance can vary.
