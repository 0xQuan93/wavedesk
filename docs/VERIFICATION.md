# Verification — 2027-01-01

Verified locally on Linux with Python 3.12.3:

- All standard-library backend tests passed, including live loopback HTTP requests, static routes, Host/Origin protection, stale cache retention, classified upstream errors, shorter failure retry TTL, search/prices stale envelopes, optional AI failure, local AI readiness probe (ready / model-missing / unreachable), early recap refusal when Ollama is unavailable, deterministic recap/draft generation, `/health` WaveDesk identity with unchecked `localAI`, `--status` / busy-port already-running detection (and refusal to treat foreign HTTP as WaveDesk), including that `--status` still identifies a live desk when `http_proxy` is set, `--open` reuse of an already-running desk (exit 0 + browser open), and `--stop` / `POST /shutdown` that only stops a confirmed WaveDesk (foreign HTTP refused; no PID kill; shutdown JSON is flushed before the server stops).
- `python3 server.py --check` passed without networking; `node --check web/app.js` passed.
- Started on a separate test port, checked `/health` (`app: WaveDesk`), confirmed `--status` exit 0 against that port and exit 1 against a free port, confirmed `--open` reuse against the live desk, stopped with `--stop`, and confirmed `--status` then reported not running. Repeated real-process `--stop` 40 times without a truncated-response failure.

Earlier (2026-09-17) on Linux with Python 3.14.7 and headless Chromium: browser interface rendered at 720×1000 and 390×844 with public battle/event rows and CoinGecko prices; no horizontal clipping observed.

Not verified: actual Windows/macOS execution, native desktop wrappers, browser shortcut creation, interactive coin-search/tab/draft clicks, or a real model-generated recap in this standalone app. Recap tests use deterministic responses and mocked Ollama tag probes. Public API availability and model performance can vary.
