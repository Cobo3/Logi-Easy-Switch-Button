"""Binds an Easy-Switch channel change to a mouse button in Logi Options+.

Options+ only offers Easy-Switch inside the Actions Ring. The ring runs it through the Logi plugin
service's own action, `$@Generic___@EasySwitch`, with the device and channel as parameters. A button
can run the same action through an LPS_ACTION macro, which the Options+ UI never offers for buttons,
so this script writes that macro into the button's slot in Options+'s settings database.

The agent only plays that macro while Options+'s beta feature for plugin actions is on, so this also
turns that on: the feature flag in the agent's feature-flag cache and the beta feature in the settings.

Options+ must be stopped while this runs: its agent keeps the settings in memory and would write over
the change. Run with --list to see the button slots of your devices.
"""
import argparse
import json
import os
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

EASY_SWITCH_ACTION = "$@Generic___@EasySwitch"
CARD_ID = "card_easy_switch_button"
BUTTON_PAGE = "UI_PAGE_BUTTONS"

# The agent plays LPS_ACTION macros only while the beta feature lps_integration is enabled, and offers that
# beta feature only while the feature flag lps_beta_integration_enabled is on (it defaults to off).
PLUGIN_ACTIONS_FLAG = "lps_beta_integration_enabled"
PLUGIN_ACTIONS_BETA = "lps_integration"


def easy_switch_card(device: str, channel: int) -> dict:
    """A button card that switches `device` (the id at the end of its slot names, e.g. 2b042) to
    `channel`, numbered 1 to 3 as on the mouse; the plugin service counts from 0."""
    if channel not in (1, 2, 3):
        raise ValueError(f"Easy-Switch channels are 1 to 3, not {channel}.")
    return {
        "attribute": "MACRO_PLAYBACK",
        "id": CARD_ID,
        "macro": {
            "type": "LPS_ACTION",
            "lpsAction": {"actionId": EASY_SWITCH_ACTION,
                          "parameters": {"device": device, "channel": str(channel - 1)}},
        },
        "name": f"Easy-Switch to channel {channel}",
    }


def device_of(slot_id: str) -> str:
    """The device id Easy-Switch wants is the end of the slot's device part: mx-master-4-2b042_c416 → 2b042."""
    device_part = slot_id.rsplit("_", 1)[0]
    return device_part.rsplit("-", 1)[1]


def _assignments(settings: dict):
    for key in settings.get("profile_keys", []):
        yield from settings[key]["assignments"]


def bind_easy_switch(settings: dict, slot_id: str, card: dict) -> int:
    """Puts `card` on `slot_id` in every profile that has that slot; returns how many it changed."""
    targets = [a for a in _assignments(settings) if a["slotId"] == slot_id]
    if not targets:
        raise KeyError(f"No profile has the slot {slot_id}. Run with --list to see the slots.")
    for assignment in targets:
        assignment["card"] = card
        assignment["cardId"] = card["id"]
    return len(targets)


def enable_plugin_actions_flag(features_cache: dict):
    """Turns the flag on in the agent's cached feature flags, a list of the names of the flags that are on."""
    flags = features_cache.setdefault("featureFlags", [])
    if PLUGIN_ACTIONS_FLAG not in flags:
        flags.append(PLUGIN_ACTIONS_FLAG)


def enable_plugin_actions_beta(settings: dict):
    settings.setdefault("beta_testing_features", {})[PLUGIN_ACTIONS_BETA] = {"enabled": True}


def slots(settings: dict) -> list[tuple[str, str]]:
    """The button slots of the default profile, with the name of what each one does."""
    first_profile = settings[settings["profile_keys"][0]]
    return [(a["slotId"], a["card"].get("name", "?")) for a in first_profile["assignments"]
            if BUTTON_PAGE in a.get("tags", [])]


def settings_db_path() -> Path:
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / "LogiOptionsPlus" / "settings.db"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "LogiOptionsPlus" / "settings.db"
    raise SystemExit("Logi Options+ only runs on Windows and macOS.")


def features_cache_path() -> Path:
    if sys.platform == "win32":
        return Path(os.environ["PROGRAMDATA"]) / "LogiOptionsPlus" / "features_cache.json"
    if sys.platform == "darwin":  # unverified: the macOS counterpart of ProgramData
        return Path("/Library/Application Support/LogiOptionsPlus/features_cache.json")
    raise SystemExit("Logi Options+ only runs on Windows and macOS.")


def _turn_on_plugin_actions_flag(path: Path) -> Path:
    """Adds the flag to the agent's feature-flag cache, after backing it up; returns the backup."""
    original = path.read_text(encoding="utf-8") if path.exists() else '{"featureFlags": []}'
    backup = path.with_name(f"{path.name}.backup-{datetime.now():%Y-%m-%d_%H-%M-%S}")
    backup.write_text(original, encoding="utf-8")
    cache = json.loads(original)
    enable_plugin_actions_flag(cache)
    path.write_text(json.dumps(cache, indent=1), encoding="utf-8")  # the agent's own layout
    return backup


def agent_is_running() -> bool:
    if sys.platform == "win32":
        listing = subprocess.run(["tasklist", "/FI", "IMAGENAME eq logioptionsplus_agent.exe", "/NH"],
                                 capture_output=True, text=True).stdout
        return "logioptionsplus_agent" in listing.lower()
    return subprocess.run(["pgrep", "-x", "logioptionsplus_agent"], capture_output=True).returncode == 0


def _read(connection: sqlite3.Connection) -> tuple[int, dict]:
    row_id, blob = connection.execute("SELECT _id, file FROM data").fetchone()
    return row_id, json.loads(blob)


def _write(connection: sqlite3.Connection, row_id: int, settings: dict):
    # The same layout Options+ writes, so the only difference in the file is the button.
    blob = json.dumps(settings, indent=2, sort_keys=True, ensure_ascii=False).encode("utf-8")
    connection.execute("UPDATE data SET file = ? WHERE _id = ?", (blob, row_id))
    connection.commit()


def _back_up(connection: sqlite3.Connection, database: Path) -> Path:
    backup = database.with_name(f"settings.db.backup-{datetime.now():%Y-%m-%d_%H-%M-%S}")
    copy = sqlite3.connect(backup)
    connection.backup(copy)
    copy.close()
    return backup


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--list", action="store_true", help="list the button slots and exit")
    parser.add_argument("--slot", help="button slot, e.g. mx-master-4-2b042_c416 (the thumb button)")
    parser.add_argument("--channel", type=int, help="Easy-Switch channel to switch to, 1 to 3")
    parser.add_argument("--database", type=Path, default=None, help="settings.db to edit (default: Options+'s own)")
    parser.add_argument("--features-cache", type=Path, default=None,
                        help="feature-flag cache to edit (default: Options+'s own features_cache.json)")
    args = parser.parse_args()

    database = args.database or settings_db_path()
    connection = sqlite3.connect(database)
    _, settings = _read(connection)

    if args.list:
        for slot_id, name in slots(settings):
            print(f"{slot_id:40} {name}")
        return
    if not args.slot or not args.channel:
        parser.error("--slot and --channel are required unless --list is given")
    if args.database is None and agent_is_running():
        raise SystemExit("Stop Logi Options+ first: its agent would write over this change.")

    device = device_of(args.slot)
    card = easy_switch_card(device, args.channel)
    backup = _back_up(connection, database)
    row_id, settings = _read(connection)
    changed = bind_easy_switch(settings, args.slot, card)
    enable_plugin_actions_beta(settings)
    _write(connection, row_id, settings)
    connection.close()
    flags_backup = _turn_on_plugin_actions_flag(args.features_cache or features_cache_path())
    print(f"{args.slot} now switches device {device} to channel {args.channel} "
          f"({changed} profile{'s' if changed != 1 else ''}), and buttons may run plugin actions.\n"
          f"Backups: {backup}\n         {flags_backup}")


if __name__ == "__main__":
    main()
