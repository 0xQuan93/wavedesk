# Make WaveDesk fit a desktop

The shared contract is a loopback HTTP service and browser UI. Start with that working; desktop-specific presentation belongs in an optional adapter.

## Agent recipe

1. **Inspect.** Identify the OS and desktop, Python 3.10+ command, available browsers, repository path, and whether port 8992 is free. On Linux, distinguish Wayland and X11 before considering native window controls.
2. **Prove the core.** Run `server.py --check`, start the server, load its exact `127.0.0.1` URL, and inspect the feed and prices. Check compact and wider layouts. Missing network access should remain a visible unavailable/stale state.
3. **Choose a surface.** A normal resized browser window is the universal fallback. If an installed browser supports app mode or app shortcuts, use it for a separate, compact window. Discover its executable and actual supported options; do not assume Chrome exists or copy Linux paths onto another OS.
4. **Make launch and stop explicit.** An optional user-local launcher should locate this checkout, quote paths with spaces, and start the selected Python interpreter. Run `python3 server.py --status --port N` (or `py -3` on Windows) before starting: exit 0 and a JSON `running: true` mean WaveDesk is already up—reuse that URL. Prefer `python3 server.py --open --port N` when the goal is “show the desk”: if WaveDesk is already bound, it opens the existing URL and exits 0. If the port is occupied by something else, choose another `--port`; never stop an unrelated listener. Stop with `python3 server.py --stop --port N` (confirms WaveDesk over loopback, then `POST /shutdown`) or Ctrl+C in the server terminal—never kill by PID. Document that browser close alone does not stop the server.
5. **Verify and hand off.** Open the actual result, resize it, follow a public source link, then stop and relaunch it. List the created files and removal steps. Report native features as untested until observed on that desktop.

## Platform choices

| Desktop | Small first step | If a native widget is requested |
| --- | --- | --- |
| Linux | Browser window/app shortcut; optional user-local launcher | An adapter for the detected desktop/panel or an explicitly chosen wrapper |
| macOS | Browser window/app shortcut; optional user-local launcher | A macOS wrapper with independently verified window/lifecycle behavior |
| Windows | Browser window/app shortcut; optional user-local launcher | A Windows wrapper with independently verified window/lifecycle behavior |

Some Chromium-family browsers accept `--app=http://127.0.0.1:8992/` and `--window-size=420,760`. This is an example to validate against the installed browser, not a universal launch command. Start the server first. Browser profile/session reuse can affect the resulting window.

Always-on-top, tray presence, transparent backgrounds, taskbar behavior, and anchoring are separate requirements. Ask for a preference only when it changes the implementation materially; otherwise deliver the basic window and describe its limits. A wrapper should reuse the existing API and UI wherever possible rather than fork data-fetching or recap logic.

No autostart, login item, scheduled task, system service, window-manager rule, or global keybinding is needed for the portable version. Add such integration only when requested, with its exact stop/disable/removal path. Keep the original Omarchy installation independent.
