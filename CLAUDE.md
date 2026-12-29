# Logi Easy-Switch Button

Makes a mouse button switch the mouse to another computer (Easy-Switch) in Logi Options+, which only offers
that in its Actions Ring. Toni's setup: MX Master 4, channel 1 = Windows PC (Bolt receiver), channel 2 =
MacBook Pro (Bluetooth); the thumb button (slot `mx-master-4-2b042_c416`) switches to the other machine.
The README explains how it works and the facts it relies on; read it first.

## Status

- **Windows: works** (2026-12-06, Options+ 3.0, agent build 6.4.3).
- **macOS: works** (2026-12-06, `bind-easy-switch-mac.sh`). The slot ids match Windows; the feature-flag
  cache is `/Library/Application Support/Logi/LogiOptionsPlus/features_cache.json` (root-owned); the agent
  is started by `/Library/LaunchAgents/com.logi.optionsplus.plist` (label `com.logi.cp-dev-mgr`). `find`
  over `~/Library/Application Support` exits 1 on privacy-protected folders, even as root: with
  `set -euo pipefail` that ends the script silently, so ignore its status.
- **Any button from the UI** (2026-12-06): the script adds Smart Actions "Easy-Switch to channel 1/2/3" to
  `macros.db`; Options+ lists Smart Actions in every button's action list. Verified on Windows by importing
  one through the UI and running *Try it*; not yet by a real button press, nor on macOS.
- Open question: whether Options+ rewrites `features_cache.json` when it fetches online flags, which would
  drop `lps_beta_integration_enabled` and silently disable the button.
- **Agent crashes** (2026-12-13): the Windows agent died about once a day in Flow's network code, not in
  anything this tool touches (README, "If Options+ crashes now and then"). The Flow pairing was removed on
  both machines that day (`flow` folders deleted) and stayed gone after the mouse went to the Mac and back:
  each machine's `flow\devices\176194_2332587052.xml` names only itself (`hostId` of the other peers is
  empty) and the PC's verbose log has no discovery or connection attempt. Still to confirm: no new dump in
  the days after. If one appears, compare its stack with this one before blaming Flow again.
- **Agent replaced without a dump** (2026-12-17, ~14:00): Toni reported a crash, but no dump was written
  and nothing reached the event log. The agent from logon (09:41) stayed connected to the updater until
  14:04:06; Toni opened Options+ at 14:00:45 and it started a new agent at 14:04:05. So the old agent was
  alive until then: hung, or ended by hand, not the Flow exception. Cause unknown; most likely the backlog
  below.
- **Agent minutes behind, buttons dead** (2026-12-18, 19:50, Options+ 3.10): no crash, no dump, agent
  idle on CPU. Its process watcher turns every process start and stop into an `/applications/event/raw`
  job, and each costs ~0.5 s (profile re-evaluation; chrome.exe matches the Chrome app profile). Parallel
  Claude sessions running vitest workers and Playwright Chrome spawn processes faster than that: at 19:52
  local the log was firing events stamped 18:45:37 **UTC** (the `time:` field and the log's file name are
  UTC, its lines local), so ~6 min behind and growing. `SET /v2/trigger/event` is a button press or release
  (`on_trigger_event: slot_id=..., state=1/2`); one release was handled 24 s late, and while a press is
  pending the agent drops app switches (`There are pending tasks. Cannot process foreground application
  event!`). Restarting the agent clears it; it returns while the churn lasts. Hence the watchdog (README).
- **Watchdog** (2026-12-18): `options_plus_watchdog.py`, installed by `install-watchdog.ps1` as an elevated
  logon task. The agent's pipe (`\\.\pipe\logitech_kiros_agent-<hash>`, frames: u32 LE total, u32 BE 4,
  `json`, u32 BE length, JSON `{msgId, verb, path, payload}`) rejects our clients ("failed security
  check"), so the probe reads the verbose log instead. `--disable_logging` deletes the log, after zipping it (with `settings.db`) onto
  the Desktop as `LogiOptionsPlus-<UTC time>-logs.zip.log`: the probes left hundreds there until 2026-12-28, when
  the watchdog began removing its own. Probe verified
  live (agent noticed the marker in 4-14 s, both with logging off and already on). Restart verified from
  the installed task (20:18): agent ended by hand, watchdog restarted Options+ 80 s later (two 1-min checks
  + ~10 s restart); new agent, broker, updater and plugin service, the mouse in `devices.json`, the beta flag
  kept. Installed on COBOPC 2026-12-18. Restart on a real hang seen 2026-12-28 (below).
- **Agent stuck on a press, and the watchdog late** (2026-12-28, ~18:00): extra buttons dead, no crash, no
  dump. One `SET /v2/trigger/event` job (1610523) stayed pending for the two minutes sampled, so new presses
  arrived (`cid 83 pressed`) and did nothing; events were fired ~11 min late (Power Creep's test scripts were
  spawning bash/sleep/Godot at ~3 events/s); the last app switch was at 17:54:47. The watchdog restarted
  Options+ at 18:18:50, but its probes at 18:02 and 18:08 had passed: they only looked for the marker process. Why the marker showed then is unknown. The probe
  now also fails on late events and on a press pending across two probes.
- **Custom gestures** (2026-12-29): `--gesture` binds Easy-Switch to one direction; works on Windows with a real
  gesture (Toni, 2026-12-29), so the agent plays an LPS_ACTION card nested in a gesture. Why not from the UI: its app.asar hides Smart Actions there with a
  hard-coded check and is integrity-checked (Electron fuse on; the hash is inside Logitech's signed exe). The
  one other way in is adding cards to `C:\Program Files\LogiOptionsPlus\data\card_presets\card_presets_win.json`,
  which fills the action lists: untried, needs admin, every update replaces it, and its sha256 is listed in
  `installation.json`. A Smart Action on a button is stored as `{"attribute": "MACRO_REF", "id": <its id>, ...}`;
  whether the agent resolves one nested in a gesture is unknown, so the tool writes the LPS_ACTION card itself.
- **Click while held** (2026-12-29): slot `mx-master-4-2b042_c195` (the front thumb button) → F20 →
  `click_while_held.ahk`. Works with the real button (Toni, 2026-12-29), so Options+ holds
  a KEYSTROKE card's key down while the button is held. On COBOPC it runs from `D:\AHK Scripts\Click While Held.ahk`,
  a copy: copy it there again after changing it here. `Click while held.lnk` in the Startup folder starts it.
- Reading the log: a healthy agent fires events from `process_watcher_win.cpp:748`, on time; the stuck one fired
  held-back events from `process_watcher.cpp:23`, with old `time:` stamps. A fresh agent logged none
  of the latter in two minutes, so don't wait for it as a sign of health.

## Working on it

- Tests: `python -m unittest` in this folder (standard library only; the Mac's python3 is 3.9, so keep the
  code 3.9-compatible).
- Options+ must be fully stopped while settings are edited: its agent keeps them in memory and writes them
  back. On Windows that needs an elevated shell (`OptionsPlusUpdaterService` runs as SYSTEM, the app
  broker runs elevated); killing the agent from a normal shell leaves the elevated broker behind and breaks
  the Actions Ring until an elevated `Restart-Service OptionsPlusUpdaterService`.
- Diagnosing a press: `logioptionsplus_agent --enable_logging` turns on verbose logging for 24 h (Windows
  logs: `%LOCALAPPDATA%\Temp\com.logi.optionsplus.agent.logs\`). A press shows as
  `programmable feature devN keys change event, cid 416 pressed`, then `_create_playstate: type: LPS_ACTION`;
  `SET /macros/playback/execute failed: Invalid macro` means the beta feature gate is closed. A
  directory listing shows the growing log as 0 bytes: read it, don't trust the size.
- Diagnosing a crash: the agent's dumps are in
  `%LOCALAPPDATA%\LogiOptionsPlus\sentry_db_logioptionsplus_agent\reports\` (Crashpad; nothing reaches the
  event log), with the run's history in `attachments\<id>\__sentry-breadcrumb*`. No debugger is installed;
  a dump reads well enough in Python: unwind the crashing thread with each module's `.pdata`, take the
  thrown type from the `0xE06D7363` record's ThrowInfo, and name the agent's functions by the strings they
  reference (it keeps function names and source paths as log text). Copy a dump out at once: the agent
  prunes the database when it starts, and the 12 and 13 Dec dumps were gone by 17 Dec. To time an agent's
  death without a dump, read the updater's breadcrumbs
  (`sentry_db_logioptionsplus_updater\<run>.run\__sentry-breadcrumb*`): its `api_server` logs each agent
  connecting and disconnecting.
- After a crash nothing restarts the Windows agent; opening Options+ does (the agent then runs as a child
  of the UI process, with no arguments).
- The gate chain was found by disassembling the Windows agent (`macros_endpoint_impl::_create_playstate`,
  `feature_decisions::load_json`, `BetaTestingEndpointImpl`); after an Options+ update, recheck there first.
- When a feature or fix is finished and its tests pass, commit it and push to `main` without asking.
