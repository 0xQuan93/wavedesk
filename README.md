# WaveDesk

[![Portable checks](https://github.com/0xQuan93/wavedesk/actions/workflows/tests.yml/badge.svg)](https://github.com/0xQuan93/wavedesk/actions/workflows/tests.yml) · [MIT license](LICENSE)

A small, local WaveWarZ and crypto desk that you can give to your coding agent and adapt to your computer.

WaveDesk runs a Python server and a responsive browser interface. It shows public battles and events, CoinGecko prices and coin search, with optional local AI recaps and manually reviewed X drafts. The portable core needs **Python 3.10+ and a browser**, with no pip packages, account, API key, or private companion service.

This is a standalone adaptation of the original Omarchy Wave Desk. The original native widget and its installation remain separate.

## Start here

Clone or download [the repository](https://github.com/0xQuan93/wavedesk), then open a terminal in its folder. On Linux or macOS:

```sh
python3 server.py --check
python3 server.py --open
```

On Windows, in PowerShell:

```powershell
py -3 server.py --check
py -3 server.py --open
```

If your Python command is `python`, substitute it above. Use Python 3.10 or newer. Open **http://127.0.0.1:8992/** if the browser does not open automatically. Keep the terminal running; press **Ctrl+C** there to stop the server. Closing the browser does not stop it.

Optional settings:

```sh
python3 server.py --open --port 8992 --handle YOUR_HANDLE --model qwen3.5:4b
python3 server.py --help
```

`--handle` selects an optional public artist name/handle match; it does not connect a wallet or establish identity. Choose another `--port` if 8992 is busy and use that port in the browser URL. `--check` checks local configuration and assets without networking, then exits; it does not test upstream APIs or Ollama availability. `--status` probes loopback only to see whether WaveDesk is already serving that port (exit 0 if yes); if the port is busy with something else, keep that process and pick another `--port`. Starting on a busy port that already hosts WaveDesk prints the existing URL instead of asking you to kill an unknown listener. With `--open`, that case opens the existing desk in your browser and exits successfully. `--stop` asks a confirmed WaveDesk on that port to shut down over loopback; it never kills by PID and refuses foreign listeners. Ctrl+C in the server terminal still works.

## Give it to your agent

Copy this request with the repository folder or link:

> Set up WaveDesk on this computer. Read AGENTS.md and docs/desktop-adapters.md first. Inspect my OS, available Python, and browsers. Run diagnostics, launch it, and verify the UI and start/stop behavior. Make it convenient to open as a small desktop window using what is already installed. Keep the portable core independent of my OS. Use a browser window first; explain any native widget or always-on-top limitations. Don't add autostart or change system settings unless I ask. Report what you actually tested and how I can open and stop it.

A compact browser window is the portable widget experience. Native panels, tray icons, transparent overlays, and always-on-top behavior need a desktop-specific adapter; they are not supplied by the web page. See the [desktop adaptation recipe](docs/desktop-adapters.md).

## Optional local recaps

Recaps use Ollama at `http://127.0.0.1:11434` and default to `qwen3.5:4b`. With Ollama installed and running, prepare that model using:

```sh
ollama pull qwen3.5:4b
```

Model downloads use disk space and network bandwidth. The feed and prices work without Ollama. Choose another installed chat model with `--model MODEL_NAME`; model compatibility and recap quality still need checking. The Local recap tab reports whether Ollama is reachable and whether the configured model is installed before you wait on generation; if either is missing, WaveDesk says so immediately instead of hanging on a long timeout. Generation is on demand and may take several minutes on a CPU. Recaps can be wrong: review the source results and drafts before using them. Opening an X draft lets you review it on X; WaveDesk does not publish it.

## Data and boundaries

- The HTTP server binds to `127.0.0.1` only. Use the printed address, not a LAN address or `localhost` alias.
- Public data comes from `wavewarz.info` and CoinGecko. Fetches require internet access and can be delayed, rate-limited, or unavailable; last-known results stay marked stale with a short classified error, and failed URLs retry sooner than a successful refresh.
- Optional recap requests send bounded public battle facts to local Ollama. There are no wallet transactions, secrets, automatic posts, or cloud AI credentials.
- A public leaderboard match is not wallet ownership verification. Quick battles contain song titles; event and round winners must remain distinct.

## Compatibility and development

| Platform | Portable approach | Verification |
| --- | --- | --- |
| Linux | Python + browser; optional desktop adapter | Python 3.14 + Chromium verified; see verification notes |
| macOS | Python + browser; optional app shortcut | Not tested on macOS hardware |
| Windows | Python + browser; optional app shortcut | Not tested on Windows hardware |

No OS-specific runtime is required by the portable core. This is a portability design, not a claim that every browser or desktop has been tested.

```sh
python3 -m unittest discover -v
```

Read [AGENTS.md](AGENTS.md) before modifying the project and [docs/API.md](docs/API.md) when building an adapter. WaveDesk is open source under the [MIT license](LICENSE). Contributions and desktop adapters are welcome. The license covers this repository’s code; upstream data and services retain their own terms. This is an independent community project, not an official WaveWarZ or CoinGecko product.

See [verification notes](docs/VERIFICATION.md) for tested behavior and remaining checks. Cross-platform CI is configured in `.github/workflows/tests.yml`; see the badge above for current results.
