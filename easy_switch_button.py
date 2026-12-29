"""Lets any mouse button switch the mouse to another computer (Easy-Switch) in Logi Options+.

Options+ only offers Easy-Switch inside the Actions Ring. The ring runs it through the Logi plugin
service's own action, `$@Generic___@EasySwitch`, with the device and channel as parameters. A card can
run the same action through an LPS_ACTION macro, which the Options+ UI never offers for buttons. So this
adds Smart Actions "Easy-Switch to channel 1" to 3 for each mouse, each made of one such card: Options+
offers every Smart Action for every button, so any button can then get Easy-Switch from its own action
list. With --slot it also writes the card straight into a button's slot in the settings.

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
import time
import uuid
from datetime import datetime
from pathlib import Path

EASY_SWITCH_ACTION = "$@Generic___@EasySwitch"
CARD_ID = "card_easy_switch_button"
BUTTON_PAGE = "UI_PAGE_BUTTONS"

# click_while_held.ahk clicks for as long as this key is down. No keyboard has it, so nothing else uses it.
CLICK_WHILE_HELD_KEY = {"code": 111, "displayCharacter": "F20", "virtualKeyId": "VK_F20"}

CUSTOM_GESTURES = "custom_gesture"
GESTURE_DIRECTIONS = ("up", "down", "left", "right", "click")  # click: pressing without moving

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


def click_while_held_card() -> dict:
    """A button card that holds down the key click_while_held.ahk waits for, as long as the button is held."""
    return {
        "attribute": "MACRO_PLAYBACK",
        "id": "card_global_presets_keyboard_shortcut",
        "macro": {"type": "KEYSTROKE", "actionName": CLICK_WHILE_HELD_KEY["displayCharacter"],
                  "keystroke": {**CLICK_WHILE_HELD_KEY, "modifiers": []}},
        "name": "ASSIGNMENT_NAME_KEYBOARD_SHORTCUT",
        "tags": ["PRESET_TAG_KEY_OR_BUTTON"],
    }


def easy_switch_smart_actions(devices: list, platform: str) -> list:
    """Smart Actions "Easy-Switch to channel 1" to 3 for each device (a mouse's model id, e.g. 2b042).

    The Options+ UI offers every Smart Action for every button, so these put Easy-Switch in each button's
    action list. Their ids are fixed per device and channel, so adding them again replaces them.
    `platform` is WIN or OSX, as Options+ marks the Smart Actions it makes on each system."""
    actions = []
    for device in devices:
        for channel in (1, 2, 3):
            name = (f"Easy-Switch to channel {channel}" if len(devices) == 1
                    else f"Easy-Switch {device} to channel {channel}")
            actions.append({
                "cards": [easy_switch_card(device, channel)],
                "customCategories": {},
                "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"easy-switch-button/{device}/{channel}")),
                "lastEditTimestamp": str(int(time.time() * 1000)),
                "name": name,
                "originType": "CUSTOM",
                "platform": platform,
            })
    return actions


def add_smart_actions(macros: dict, actions: list):
    """Adds `actions` to Options+'s Smart Actions (macros.db), replacing any with the same id."""
    stored = macros.setdefault("macro_infos", {}).setdefault("macroInfos", [])
    new_ids = {action["id"] for action in actions}
    stored[:] = [action for action in stored if action["id"] not in new_ids] + actions


def mice(settings: dict) -> list:
    """The model ids of the mice Options+ has seen: the device ids Easy-Switch wants."""
    devices = settings.get("ever_connected_devices", {}).get("devices", [])
    return [d["deviceModel"] for d in devices if d.get("deviceType") == "MOUSE"]


def device_of(slot_id: str) -> str:
    """The device id Easy-Switch wants is the end of the slot's device part: mx-master-4-2b042_c416 → 2b042."""
    device_part = slot_id.rsplit("_", 1)[0]
    return device_part.rsplit("-", 1)[1]


def _assignments(settings: dict):
    for key in settings.get("profile_keys", []):
        yield from settings[key]["assignments"]


def bind_card(settings: dict, slot_id: str, card: dict) -> int:
    """Puts `card` on `slot_id` in every profile that has that slot; returns how many it changed."""
    targets = [a for a in _assignments(settings) if a["slotId"] == slot_id]
    if not targets:
        raise KeyError(f"No profile has the slot {slot_id}. Run with --list to see the slots.")
    for assignment in targets:
        assignment["card"] = card
        assignment["cardId"] = card["id"]
    return len(targets)


def bind_easy_switch_to_gesture(settings: dict, slot_id: str, direction: str, card: dict) -> int:
    """Puts `card` on one direction of `slot_id`'s custom gestures, in every profile where the button is set to
    them; returns how many it changed. The Options+ UI hides Smart Actions there, but the agent plays the card."""
    gestures = [a["card"]["nestedCards"][CUSTOM_GESTURES] for a in _assignments(settings)
                if a["slotId"] == slot_id and a["card"].get("selectedNestedCard") == CUSTOM_GESTURES]
    if not gestures:
        raise KeyError(f"No profile has {slot_id} set to Custom gestures. Choose that for the button in Options+ first.")
    for gesture in gestures:
        gesture["nestedCards"][direction] = card
    return len(gestures)


def enable_plugin_actions_flag(features_cache: dict):
    """Turns the flag on in the agent's cached feature flags, a list of the names of the flags that are on."""
    flags = features_cache.setdefault("featureFlags", [])
    if PLUGIN_ACTIONS_FLAG not in flags:
        flags.append(PLUGIN_ACTIONS_FLAG)


def enable_plugin_actions_beta(settings: dict):
    """Enables the beta feature in the settings' beta features, which Options+ keeps as a JSON string once it
    has read them; a feature is on when it is `true` (the form Options+ writes) or `{"enabled": true}`."""
    features = settings.get("beta_testing_features", {})
    stored_as_text = isinstance(features, str)
    if stored_as_text:
        features = json.loads(features)
    features[PLUGIN_ACTIONS_BETA] = True
    settings["beta_testing_features"] = json.dumps(features, separators=(",", ":")) if stored_as_text else features


def slots(settings: dict) -> list[tuple[str, str]]:
    """The button slots of the default profile, with the name of what each one does."""
    first_profile = settings[settings["profile_keys"][0]]
    return [(a["slotId"], a["card"].get("name", "?")) for a in first_profile["assignments"]
            if BUTTON_PAGE in a.get("tags", [])]


def options_data_folder() -> Path:
    """Where Options+ keeps settings.db (button assignments) and macros.db (Smart Actions)."""
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / "LogiOptionsPlus"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "LogiOptionsPlus"
    raise SystemExit("Logi Options+ only runs on Windows and macOS.")


def smart_action_platform() -> str:
    return "OSX" if sys.platform == "darwin" else "WIN"


def features_cache_path() -> Path:
    if sys.platform == "win32":
        return Path(os.environ["PROGRAMDATA"]) / "LogiOptionsPlus" / "features_cache.json"
    if sys.platform == "darwin":
        return Path("/Library/Application Support/Logi/LogiOptionsPlus/features_cache.json")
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


def _read(connection: sqlite3.Connection) -> tuple:
    """settings.db and macros.db both keep everything in one JSON blob in table `data`."""
    row_id, blob = connection.execute("SELECT _id, file FROM data").fetchone()
    return row_id, json.loads(blob)


def _write(connection: sqlite3.Connection, row_id: int, data: dict):
    # The same layout Options+ writes, so the only difference in the file is what this changed.
    blob = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False).encode("utf-8")
    connection.execute("UPDATE data SET file = ? WHERE _id = ?", (blob, row_id))
    connection.commit()


def _edit(database: Path, change) -> Path:
    """Backs `database` up next to itself, then applies `change` to its JSON; returns the backup."""
    backup = database.with_name(f"{database.name}.backup-{datetime.now():%Y-%m-%d_%H-%M-%S}")
    connection = sqlite3.connect(database)
    try:
        copy = sqlite3.connect(backup)
        connection.backup(copy)
        copy.close()
        row_id, data = _read(connection)
        change(data)
        _write(connection, row_id, data)
    finally:
        connection.close()
    return backup


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--list", action="store_true", help="list the button slots and exit")
    parser.add_argument("--slot", help="also bind this button slot directly, e.g. mx-master-4-2b042_c416 (the thumb button)")
    parser.add_argument("--channel", type=int, help="with --slot: the Easy-Switch channel it switches to, 1 to 3")
    parser.add_argument("--gesture", choices=GESTURE_DIRECTIONS,
                        help="with --slot: bind this direction of the button's custom gestures instead of the whole button")
    parser.add_argument("--click-while-held", action="store_true",
                        help="with --slot, and only that: the button left-clicks repeatedly while held (needs click_while_held.ahk)")
    parser.add_argument("--device", action="append",
                        help="mouse to make Smart Actions for, e.g. 2b042 (default: every mouse Options+ has seen)")
    parser.add_argument("--data-folder", type=Path, default=None,
                        help="folder with the settings.db and macros.db to edit (default: Options+'s own)")
    parser.add_argument("--features-cache", type=Path, default=None,
                        help="feature-flag cache to edit (default: Options+'s own features_cache.json)")
    args = parser.parse_args()

    folder = args.data_folder or options_data_folder()
    settings_db, macros_db = folder / "settings.db", folder / "macros.db"
    connection = sqlite3.connect(settings_db)
    _, settings = _read(connection)
    connection.close()

    if args.list:
        for slot_id, name in slots(settings):
            print(f"{slot_id:40} {name}")
        return
    if args.data_folder is None and agent_is_running():
        raise SystemExit("Stop Logi Options+ first: its agent would write over this change.")

    if args.click_while_held:
        if not args.slot or args.channel or args.gesture:
            parser.error("--click-while-held goes with --slot, and without --channel or --gesture")
        backup = _edit(settings_db, lambda data: bind_card(data, args.slot, click_while_held_card()))
        print(f"{args.slot} now clicks while held. Backup:\n  {backup}")
        return

    if bool(args.slot) != bool(args.channel):
        parser.error("--slot and --channel go together")
    if args.gesture and not args.slot:
        parser.error("--gesture needs --slot and --channel")
    devices = args.device or mice(settings)
    if not devices:
        raise SystemExit("Options+ has seen no mouse; name one with --device (the id at the end of its slot names).")

    def change_settings(data):
        if args.slot:  # first, so an unknown slot stops the run before anything is written
            card = easy_switch_card(device_of(args.slot), args.channel)
            if args.gesture:
                changed = bind_easy_switch_to_gesture(data, args.slot, args.gesture, card)
            else:
                changed = bind_card(data, args.slot, card)
            target = f"{args.slot} ({args.gesture})" if args.gesture else args.slot
            print(f"{target} now switches to channel {args.channel} "
                  f"({changed} profile{'s' if changed != 1 else ''}).")
        enable_plugin_actions_beta(data)
    backups = [_edit(settings_db, change_settings)]

    actions = easy_switch_smart_actions(devices, smart_action_platform())
    backups.append(_edit(macros_db, lambda macros: add_smart_actions(macros, actions)))
    print(f"Smart Actions added: {', '.join(action['name'] for action in actions)}.\n"
          "In Options+, pick one for any button: its action list shows them under Smart Actions.")

    backups.append(_turn_on_plugin_actions_flag(args.features_cache or features_cache_path()))
    print("Buttons may run plugin actions. Backups:\n  " + "\n  ".join(str(backup) for backup in backups))


if __name__ == "__main__":
    main()
