# Logi Easy-Switch Button

Makes a mouse button switch the mouse to another computer (Easy-Switch) in Logi Options+, which only offers
that in its Actions Ring. Toni's setup: MX Master 4, channel 1 = Windows PC (Bolt receiver), channel 2 =
MacBook Pro (Bluetooth); the thumb button (slot `mx-master-4-2b042_c416`) switches to the other machine.
The README explains how it works and the facts it relies on; read it first.

## Status

- **Windows: works** (2026-12-06, Options+ 3.0, agent build 6.4.3).
- **macOS: `bind-easy-switch-mac.sh` has never run.** Its guesses: the location of `features_cache.json`
  (it searches for it), the launch agent that runs `logioptionsplus_agent`, the process name, and that the
  slot ids match Windows. It checks each before changing anything; fix the script where a guess fails.
- Open question: whether Options+ rewrites `features_cache.json` when it fetches online flags, which would
  drop `lps_beta_integration_enabled` and silently disable the button.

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
  `SET /macros/playback/execute failed: Invalid macro` means the beta feature gate is closed.
- The gate chain was found by disassembling the Windows agent (`macros_endpoint_impl::_create_playstate`,
  `feature_decisions::load_json`, `BetaTestingEndpointImpl`); after an Options+ update, recheck there first.
