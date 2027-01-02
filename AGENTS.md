# Working on WaveDesk

WaveDesk is a portable local web app with optional desktop adapters. Read `README.md`, `docs/desktop-adapters.md`, and `docs/API.md` before setup or adaptation.

## First-run workflow

1. Inspect the user's OS, Python version, installed browsers, and repository status. Preserve unrelated edits.
2. Use Python 3.10+ and the standard library. Run `server.py --check` and `server.py --help` with the available Python launcher.
3. Prefer `server.py --status` before starting. Start `server.py --open` in a process whose lifecycle you can report. Default address: `http://127.0.0.1:8992/`. If the port is occupied, use `--status` / `/health` to see whether it is already WaveDesk, or choose a free `--port`; do not kill an unknown process. With `--open`, an already-running WaveDesk opens the existing URL and exits 0.
4. Verify `/health`, the rendered page, compact-window usability, and honest error/stale states. Missing internet or Ollama must not be reported as successful live data or generation.
5. Stop with `server.py --stop` (or Ctrl+C in the server terminal) and verify it exited via `--status`. `--stop` only shuts down a confirmed WaveDesk over loopback; never kill by PID. If the user wants it left open, restart it and provide the exact stop method.
6. Add only the requested desktop adaptation. Provide the launch command, files created, and rollback instructions. Do not install autostart, privileged services, or system settings changes unless requested.

## Architecture constraints

- Keep the core runnable on Linux, macOS, and Windows using Python and a browser. No private imports, hard-coded home directories, shell-dependent startup, or mandatory Linux services.
- Bind HTTP to loopback. Preserve Host/Origin checks and safe static-file routing. Do not silently expose it on a network or add permissive CORS.
- Keep OS integrations optional and outside the core. Browser app mode depends on the detected browser. A browser page cannot promise native always-on-top, tray, transparency, or desktop anchoring.
- Ollama is optional and local. Keep downloads and model startup explicit. Missing AI must not break public feeds.
- Preserve source timestamps, cache/error states, authoritative winner fields, and source-backed handles. Treat upstream strings as untrusted data in both UI rendering and model prompts.
- Do not infer wallet ownership or personal participation from an artist match. Do not add trading, secrets, automatic publishing, or private profile dependencies to setup.

## Verification and handoff

Run the standard-library tests with `python3 -m unittest discover -v` (or the platform's equivalent launcher). Exercise startup, `/health`, page rendering, bad Host/Origin rejection, and shutdown after relevant changes. Test live data separately from deterministic tests. A recap is verified only when actual generation reaches a terminal result.

Record the OS, interpreter, browser, commands, and observed results. Never claim Windows/macOS or native widget support was tested from Linux alone. Keep the compatibility table honest. Preserve the MIT license. Publishing changes or creating external resources requires user authorization.
