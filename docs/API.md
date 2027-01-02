# Local API

Default base URL: `http://127.0.0.1:8992`. A different `--port` changes the base URL. Requests must use the expected Host and, when present, matching Origin. This API is for local adapters, not public hosting.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Browser interface |
| GET | `/index.html`, `/app.js`, `/style.css` | Bundled browser interface assets |
| GET | `/health` | Server health and configuration (`app` is `WaveDesk`, plus model/handle/port and last-known `localAI` probe or `unchecked`) |
| GET | `/wave` | Normalized public battle/event feed and optional artist match |
| GET | `/prices?ids=solana,ethereum` | Cached USD prices, 24-hour changes and source update times |
| GET | `/search?q=solana` | Bounded CoinGecko search results |
| GET | `/summary` | Current recap state and, when ready, text and manual X drafts |
| POST | `/summary` | Request on-demand local recap generation; returns HTTP 202 |
| POST | `/shutdown` | Ask this WaveDesk process to stop; returns `{ok, app, stopping, port, detail}` |

`POST /summary` does not publish anything. Poll `GET /summary` until `status` is `ready` or `error`; `idle` means no generation has started, and `running` means work is still in progress. Repeated requests while generation is running do not start parallel recaps.

`GET /health` is the adapter-friendly liveness check: it identifies this process as WaveDesk (`app`), reports the configured model/handle/port, and includes the last cached `localAI` readiness object when a probe has already run (otherwise `localAI.status` is `unchecked`). It does not contact WaveWarZ, CoinGecko, or Ollama. CLI `python3 server.py --status --port N` probes that loopback health URL directly (ignoring HTTP proxies) and exits 0 only when WaveDesk answers; a busy port that is not WaveDesk must not be killed.

`POST /shutdown` is the adapter-friendly stop: same Host/Origin checks as every other route, loopback only, and it never kills by PID. CLI `python3 server.py --stop --port N` confirms WaveDesk via `/health`, posts `/shutdown`, waits briefly for `/health` to go away, and exits 0 only when the desk has stopped. Foreign HTTP on that port is refused. `python3 server.py --open` on a port that already hosts WaveDesk opens the existing URL and exits 0 instead of failing the bind.

`GET /summary` includes a `localAI` object from a short loopback probe of Ollama (`status`: `ready`, `model-missing`, or `unreachable`; plus `model`, `detail`, and `checkedAt`). The probe is cached for about 30 seconds and does not start generation. `POST /summary` rechecks before starting work: if local AI is not ready, it returns HTTP 202 with `status: error` and the same honest `detail` instead of waiting on a long generation timeout. Missing Ollama never affects `/wave` or `/prices`.

The `/wave` response includes `battles`, `events`, `profile`, `handle`, `profileNote`, timestamps, `stale`, and upstream `errors`. Prices return a cache envelope with `data`, `fetchedAt`, `stale`, and `error`; a successful local HTTP response does not imply fresh upstream data. Search returns `coins`, `error`, `stale`, and `fetchedAt`.

Cache intervals are approximately 60 seconds for battles/events, 120 seconds for prices, and 300 seconds for artists/search. After an upstream failure, WaveDesk keeps any last-known payload, marks it `stale`, stores a short classified `error` (timeout, unreachable, rate-limited, HTTP status, invalid JSON), and retries that URL after about 15 seconds instead of waiting the full success TTL. Render the stale/error state and source timestamp alongside it.

The optional recap engine uses Ollama's local `/api/chat` endpoint at port 11434. Feed and price requests use public WaveWarZ and CoinGecko APIs. No authentication keys or private local services are needed. Consult `server.py` for the exact response shape when implementing an adapter; preserve errors and unknown results rather than replacing them with invented values.
