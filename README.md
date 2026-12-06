# Easy-Switch on a mouse button (Logi Options+)

> Unofficial. This edits Logi Options+'s internal settings and switches on a hidden beta feature; an
> Options+ update may undo or break it. Use at your own risk; every edit is backed up first.

Options+ offers Easy-Switch ("switch this device to channel N") only inside the Actions Ring. The ring runs
it through the Logi plugin service's action `$@Generic___@EasySwitch` with two parameters:

| parameter | value | example |
|-----------|-------|---------|
| `device`  | the device id at the end of its slot names | `2b042` for `mx-master-4-2b042_…` |
| `channel` | the Easy-Switch channel, **counted from 0** | `"1"` = the mouse's channel 2 |

Button assignments live in Options+'s `settings.db` (one row in table `data`, a JSON blob). A button's
`macro` can be of type `LPS_ACTION`, which runs a plugin-service action; the UI never offers it for mouse
buttons. `easy_switch_button.py` writes such a macro into a button slot:

```json
"macro": {
  "type": "LPS_ACTION",
  "lpsAction": { "actionId": "$@Generic___@EasySwitch",
                 "parameters": { "device": "2b042", "channel": "1" } }
}
```

The agent plays LPS_ACTION macros only while a beta feature is on, so the script also turns that on:

- the feature flag `lps_beta_integration_enabled`, added to `featureFlags` in the agent's feature-flag
  cache, `features_cache.json` (Windows: `C:\ProgramData\LogiOptionsPlus\`); the flag is off by default and
  hides the beta feature;
- the beta feature itself, `"beta_testing_features": {"lps_integration": {"enabled": true}}` in `settings.db`.

Without both, a press logs `SET /macros/playback/execute failed: Invalid macro` and nothing happens.

The script backs up `settings.db` and `features_cache.json` next to themselves first
(`<name>.backup-<date>`); to undo, stop Options+ and copy the backups back. Picking another action for the
button in the Options+ UI also undoes the button.

## Windows (works, 2026-12-06)

In an **elevated** PowerShell (the agent is started by a SYSTEM service and its app broker runs elevated):

```powershell
& ".\bind-easy-switch.ps1"                    # thumb button → channel 2 (the Mac)
& ".\bind-easy-switch.ps1" -Channel 3         # or another channel
```

## macOS (works, 2026-12-06)

Run, as yourself (it asks for your password once, with sudo, to write the root-owned feature-flag cache):

```sh
bash bind-easy-switch-mac.sh                              # thumb button → channel 1 (the PC)
bash bind-easy-switch-mac.sh mx-master-4-2b042_c416 2     # or another slot and channel
```

It checks first that the slot exists, finds `features_cache.json` and the launch agent that runs
`logioptionsplus_agent`, and stops without changing anything if any of them is missing. Then it stops the
agent (`launchctl bootout`), edits, and starts it again (`launchctl bootstrap`).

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
- macOS: the feature-flag cache is `/Library/Application Support/Logi/LogiOptionsPlus/features_cache.json`
  and the agent is started by the launch agent `/Library/LaunchAgents/com.logi.optionsplus.plist`.

## Open questions

- Whether Options+ rewrites `features_cache.json` when it fetches its online flags (it held through a
  restart). If the button stops working one day, check that the flag is still in that file.
