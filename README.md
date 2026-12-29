# Easy-Switch on a mouse button (Logi Options+)

> Unofficial. This edits Logi Options+'s internal settings and switches on a hidden beta feature; an
> Options+ update may undo or break it. Use at your own risk; every edit is backed up first.

Options+ offers Easy-Switch ("switch this device to channel N") only inside the Actions Ring. The ring runs
it through the Logi plugin service's action `$@Generic___@EasySwitch` with two parameters:

| parameter | value | example |
|-----------|-------|---------|
| `device`  | the device id at the end of its slot names | `2b042` for `mx-master-4-2b042_…` |
| `channel` | the Easy-Switch channel, **counted from 0** | `"1"` = the mouse's channel 2 |

A card's `macro` can be of type `LPS_ACTION`, which runs a plugin-service action; the UI never offers it
for mouse buttons:

```json
"macro": {
  "type": "LPS_ACTION",
  "lpsAction": { "actionId": "$@Generic___@EasySwitch",
                 "parameters": { "device": "2b042", "channel": "1" } }
}
```

But Options+ offers every **Smart Action** in every button's action list, and a Smart Action is a list of
such cards. So `easy_switch_button.py` adds Smart Actions **"Easy-Switch to channel 1"**, **2** and **3**,
each one card like the above, for every mouse Options+ has seen. Then, in Options+, pick one for any button:
its action list shows them under *Smart Actions*. Smart Actions live in `macros.db`, next to `settings.db`
(both one row in table `data`, a JSON blob). Running the script again replaces them rather than adding
copies. With `--slot` it also writes the card straight into one button's slot in `settings.db`.

### Custom gestures

A button's custom gestures (hold it and move the mouse) are the one place where Options+ does not offer Smart
Actions. That is a fixed check in its UI (`renderMacrosCardsDropDown` returns nothing while a custom gesture is
selected), which no setting changes, and Options+ verifies its UI files, so the script doesn't touch them. Instead,
`--gesture up|down|left|right|click` (with `--slot`) writes the Easy-Switch card into that direction: in
`settings.db`, the slot's `card.nestedCards.custom_gesture.nestedCards.<direction>`. The button must already be set
to Custom gestures in Options+. To undo one, pick another action for that direction in Options+.

### The beta feature it needs

The agent plays LPS_ACTION macros only while a beta feature is on, so the script also turns that on:

- the feature flag `lps_beta_integration_enabled`, added to `featureFlags` in the agent's feature-flag
  cache, `features_cache.json` (Windows: `C:\ProgramData\LogiOptionsPlus\`); the flag is off by default and
  hides the beta feature;
- the beta feature itself, `lps_integration: true` in `beta_testing_features` in `settings.db` (Options+
  keeps that as a JSON string, `{"lps_integration":true,...}`).

Without both, a press logs `SET /macros/playback/execute failed: Invalid macro` and nothing happens.

The script backs up `settings.db`, `macros.db` and `features_cache.json` next to themselves first
(`<name>.backup-<date>`); to undo, stop Options+ and copy the backups back. The Smart Actions can also be
removed in Options+ (Smart Actions, Manage), and picking another action for a button undoes the button.

## Windows (works, 2026-12-06)

In an **elevated** PowerShell (the agent is started by a SYSTEM service and its app broker runs elevated).
Windows' default execution policy refuses unsigned scripts, so run them through `-ExecutionPolicy Bypass`, which
lifts it for that one run only:

```powershell
powershell -ExecutionPolicy Bypass -File .\bind-easy-switch.ps1                                         # add the Smart Actions
powershell -ExecutionPolicy Bypass -File .\bind-easy-switch.ps1 -Slot mx-master-4-2b042_c416 -Channel 2  # and bind the thumb button to channel 2
powershell -ExecutionPolicy Bypass -File .\bind-easy-switch.ps1 -Slot mx-master-4-2b042_c195 -Channel 2 -Gesture left  # or one custom gesture of a button
```

## macOS (works, 2026-12-06)

Run, as yourself (it asks for your password once, with sudo, to write the root-owned feature-flag cache):

```sh
bash bind-easy-switch-mac.sh                              # add the Smart Actions
bash bind-easy-switch-mac.sh mx-master-4-2b042_c416 1     # and bind the thumb button to channel 1 (the PC)
bash bind-easy-switch-mac.sh mx-master-4-2b042_c195 1 left  # or one custom gesture of a button
```

It checks first that the slot (if given) exists, finds `features_cache.json` and the launch agent that runs
`logioptionsplus_agent`, and stops without changing anything if any of them is missing. Then it stops the
agent (`launchctl bootout`), edits, and starts it again (`launchctl bootstrap`).

## A button that left-clicks repeatedly while held (Windows)

Options+ has no action that repeats a click, so this takes two parts: the button is bound to F20, a key no keyboard
has, which Options+ holds down as long as the button is held; and `click_while_held.ahk` (AutoHotkey v2) clicks,
about 16 times a second (`HALF_PERIOD_MS`), while F20 is down. A real left click also stops it, in case Options+
loses the button's release. It can't click in windows that run elevated, because the helper doesn't.

```powershell
powershell -ExecutionPolicy Bypass -File .\install-click-while-held.ps1                                          # start the helper, now and at logon
powershell -ExecutionPolicy Bypass -File .\bind-easy-switch.ps1 -Slot mx-master-4-2b042_c195 -ClickWhileHeld     # bind the button (elevated)
```

`install-click-while-held.ps1 -Folder 'D:\AHK Scripts'` keeps the script that runs in that folder instead (a copy, as
"Click While Held.ahk"; run it again after changing the script here).

To undo it, pick another action for the button in Options+ and run `install-click-while-held.ps1 -Uninstall`.

## Different pointer speeds on each computer

The mouse keeps its DPI in itself, not per computer. After a switch it arrives at the other computer
with the previous one's DPI, and that computer's Options+ sets its own DPI only once it has seen the
mouse again, a few seconds later. The physical Easy-Switch button behaves the same way.

To avoid that, give the mouse the same DPI everywhere and set the speed difference in the operating
system, which applies at once:

1. Keep Windows at its 1:1 pointer speed: 10 of 20 on the Settings → Mouse slider (6 of 11 in the
   Control Panel's mouse properties). Each step above that multiplies the speed (11 of 20 is ×1.25) and
   skips pixels.
2. In Options+ on both computers, set the same pointer speed: the one you like on Windows.
3. On the Mac, adjust System Settings → Mouse → Tracking speed until the pointer feels right there.

## If Options+ crashes now and then: remove the Flow pairing

A mouse shared by two computers invites trying Flow. Once two computers are paired for Flow, their agents
keep connecting to each other, even with Flow switched off. In Options+ 3.0.1033036 that has a bug: when
such a connection fails, the agent dies (an unhandled "shared counter underflow" thrown in
`logitech::marconi::Device::OnConnectionMgrConnectionError`; Marconi is Flow's network layer). Nothing
starts the agent again, so the mouse loses everything Options+ does for it until Options+ is opened again.
Here it happened about once a day.

If you don't use Flow, remove the pairing: stop Options+ on both computers, delete the `flow` folder next
to `settings.db` on each (Windows: `%LOCALAPPDATA%\LogiOptionsPlus\flow`, macOS:
`~/Library/Application Support/LogiOptionsPlus/flow`) and start Options+ again. It recreates the folder
without the other computer in it, and its verbose log then shows no attempt to find or reach one, also
after the mouse has been to the other computer and back (checked on Windows, 2026-12-13: each computer's
`flow/devices/<mouse>.xml` names only itself as a peer). Not yet known: whether that ends the crashes for
good.

The agent's crashes leave no trace in the Windows event log. Their dumps are in
`%LOCALAPPDATA%\LogiOptionsPlus\sentry_db_logioptionsplus_agent\reports\`.

## Restarting the agent when it dies or falls behind (Windows)

On macOS, launchd starts the agent again after a crash. On Windows nothing does, and a crash is not the only way
to lose the buttons: the agent turns every process start and stop on the computer into a job, at about half a
second each. When something starts processes faster than that (parallel test runners, browser automation), the
agent falls minutes behind, button presses are handled late, and it ignores app switches ("There are pending
tasks. Cannot process foreground application event!"), so per-app profiles stop following the window in front.

`options_plus_watchdog.py` checks once a minute that the agent runs, and every five minutes that it still
keeps up: it starts a hidden marker process (`ping`) and waits up to two minutes for the agent's verbose log to
show it noticing that process. It is also a miss when the log shows events fired more than two minutes after
they happened, or a button press still pending from the probe before: the presses after it wait behind it.
The log is the only way to see into the agent: its pipe refuses clients not signed by Logitech. Verbose
logging is on only during the probe, because it grows by about 50 MB an hour under load. Turning it off deletes the log, but first zips it onto the Desktop
(`LogiOptionsPlus-<UTC time>-logs.zip.log`, also when you run `--disable_logging` yourself); the watchdog removes
the export its own probe causes. If something else had it on already, the watchdog leaves it on. Two misses
in a row (agent gone, or probe failed) restart Options+, at most once every ten minutes. Nothing happens while
the updater service is stopped or an installer runs: then Options+ was stopped on purpose.

Install it from an elevated PowerShell in this folder (`-Uninstall` removes it):

```powershell
powershell -ExecutionPolicy Bypass -File .\install-watchdog.ps1
```

It registers the scheduled task "Options+ watchdog": at logon, elevated (the updater service runs as SYSTEM),
no window. What it did is in `%LOCALAPPDATA%\LogiOptionsPlusWatchdog\watchdog.log`. One probe on demand, no
elevation needed: `python options_plus_watchdog.py --probe`.

## Facts this relies on (found on 2026-12-06 in the Windows agent, Options+ 3.0 / agent build 6.4.3)

- Macro type `LPS_ACTION` is 25. In `macros_endpoint_impl::_create_playstate` it gets a playstate only if
  the feature flag `logi_plugin_service_enabled` (default on) holds and the beta feature `lps_integration`
  is enabled; that beta feature counts only while the flags `beta_testing_enabled_kiros` (default on) and
  `lps_beta_integration_enabled` (default **off**) hold.
- Feature flags come from `features_cache.json` (`feature_decisions::load_json`): every name listed in
  `featureFlags` is on. Beta features come from `settings.db` keys `beta_testing_features` (each feature
  `true` or `{"enabled": true}`) and `beta_testing_features_info`.
- `LpsAction` (protobuf `logi.protocol.macros.Macro.LpsAction`) has `action_id`, `number_of_ticks`,
  `parameters` (a `google.protobuf.Struct`) and `registered_action` (bool, which allows no parameters).
- The Actions Ring's own Easy-Switch items live in the ring profile
  (`%LOCALAPPDATA%\Logi\LogiPluginService\Applications\Loupedeck72\@_defaultwin\Profiles\…\ProfileInfo.json`).
- Smart Actions (`macros.db`, `macro_infos.macroInfos`) are `{id, name, platform, cards, ...}`; `platform`
  is `WIN` or `OSX` (the agent's `Platform` enum: `ANY`, `WIN`, `OSX`). An exported Smart Action (Manage,
  then its menu, Export) is the same object as JSON, and Import accepts one with an LPS_ACTION card; its
  *Try it* plays it through `_create_playstate: type: LPS_ACTION`, like a button press.
- macOS: the feature-flag cache is `/Library/Application Support/Logi/LogiOptionsPlus/features_cache.json`
  and the agent is started by the launch agent `/Library/LaunchAgents/com.logi.optionsplus.plist`.

## Open questions

- The Mac script is untested since its slot argument was repaired (2026-12-29; it had been ignored), and so are
  custom gestures on the Mac.
- macOS Smart Actions are untested: whether the agent there takes `platform: OSX` for them.
- Whether Options+ rewrites `features_cache.json` when it fetches its online flags (it held through a
  restart). If the button stops working one day, check that the flag is still in that file.
