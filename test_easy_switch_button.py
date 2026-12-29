import json
import unittest
from pathlib import Path

from easy_switch_button import (add_smart_actions, bind_card, bind_easy_switch_to_gesture, click_while_held_card, device_of, easy_switch_card,
                                easy_switch_smart_actions, enable_plugin_actions_beta, enable_plugin_actions_flag,
                                mice, slots)

THUMB = "mx-master-4-2b042_c416"


def keystroke_card():
    return {"attribute": "MACRO_PLAYBACK", "id": "card_global_presets_keyboard_shortcut",
            "macro": {"actionName": "keyboard_none", "keystroke": {}, "type": "KEYSTROKE"},
            "name": "ASSIGNMENT_NAME_KEYBOARD_SHORTCUT"}


def assignment(slot_id, card):
    return {"card": card, "cardId": card["id"], "slotId": slot_id, "tags": ["UI_PAGE_BUTTONS"]}


def settings(*profiles):
    result = {"profile_keys": [], "language": "en"}
    for index, assignments in enumerate(profiles):
        key = f"profile-{index}"
        result["profile_keys"].append(key)
        result[key] = {"id": str(index), "assignments": assignments}
    return result


class EasySwitchCardTests(unittest.TestCase):
    def test_card_runs_the_plugin_services_easy_switch_with_a_zero_based_channel(self):
        card = easy_switch_card(device="2b042", channel=2)

        self.assertEqual({"type": "LPS_ACTION",
                          "lpsAction": {"actionId": "$@Generic___@EasySwitch",
                                        "parameters": {"device": "2b042", "channel": "1"}}},
                         card["macro"])

    def test_card_name_says_which_channel(self):
        self.assertEqual("Easy-Switch to channel 3", easy_switch_card(device="2b042", channel=3)["name"])

    def test_channels_outside_one_to_three_are_refused(self):
        for channel in (0, 4):
            with self.assertRaises(ValueError):
                easy_switch_card(device="2b042", channel=channel)


class ClickWhileHeldCardTests(unittest.TestCase):
    def test_card_holds_the_key_the_helper_script_waits_for(self):
        keystroke = click_while_held_card()["macro"]["keystroke"]
        helper = (Path(__file__).parent / "click_while_held.ahk").read_text(encoding="utf-8")

        self.assertEqual([], keystroke["modifiers"])
        self.assertIn(f"*{keystroke['displayCharacter']}::", helper)


class DeviceOfTests(unittest.TestCase):
    def test_device_id_is_the_end_of_the_slots_device_part(self):
        self.assertEqual("2b042", device_of(THUMB))


class BindTests(unittest.TestCase):
    def test_binds_the_slot_in_every_profile_that_has_it(self):
        data = settings([assignment(THUMB, keystroke_card())], [assignment(THUMB, keystroke_card())])
        card = easy_switch_card(device="2b042", channel=2)

        replaced = bind_card(data, THUMB, card)

        self.assertEqual(2, replaced)
        for key in data["profile_keys"]:
            bound = data[key]["assignments"][0]
            self.assertEqual(card, bound["card"])
            self.assertEqual(card["id"], bound["cardId"])
            self.assertEqual(THUMB, bound["slotId"])

    def test_leaves_other_slots_alone(self):
        other = assignment("mx-master-4-2b042_c83", keystroke_card())
        data = settings([assignment(THUMB, keystroke_card()), other])

        bind_card(data, THUMB, easy_switch_card(device="2b042", channel=2))

        self.assertEqual(keystroke_card(), data["profile-0"]["assignments"][1]["card"])

    def test_unknown_slot_is_refused_and_nothing_changes(self):
        data = settings([assignment(THUMB, keystroke_card())])

        with self.assertRaises(KeyError):
            bind_card(data, "mx-master-4-2b042_c999", easy_switch_card(device="2b042", channel=2))
        self.assertEqual(keystroke_card(), data["profile-0"]["assignments"][0]["card"])


def gesture_card(selected="custom_gesture"):
    directions = {direction: keystroke_card() for direction in ("up", "down", "left", "right", "click")}
    return {"attribute": "ONE_OF", "id": "card_global_presets_one_of_gesture_button", "name": "ASSIGNMENT_NAME_GESTURE",
            "nestedCards": {"custom_gesture": {"attribute": "ADAPTER_4WAYS", "nestedCards": directions},
                            "pan": {"attribute": "ADAPTER_4WAYS", "nestedCards": {"left": keystroke_card()}}},
            "selectedNestedCard": selected}


class BindGestureTests(unittest.TestCase):
    CARD = easy_switch_card(device="2b042", channel=2)

    def test_binds_only_that_direction_of_the_buttons_custom_gestures(self):
        data = settings([assignment(THUMB, gesture_card())])

        changed = bind_easy_switch_to_gesture(data, THUMB, "left", self.CARD)

        expected = gesture_card()
        expected["nestedCards"]["custom_gesture"]["nestedCards"]["left"] = self.CARD
        self.assertEqual(1, changed)
        self.assertEqual(assignment(THUMB, expected), data["profile-0"]["assignments"][0])

    def test_profiles_where_the_button_does_something_else_are_left_alone(self):
        data = settings([assignment(THUMB, gesture_card())], [assignment(THUMB, keystroke_card())])

        self.assertEqual(1, bind_easy_switch_to_gesture(data, THUMB, "up", self.CARD))
        self.assertEqual(keystroke_card(), data["profile-1"]["assignments"][0]["card"])

    def test_a_button_without_custom_gestures_is_refused_and_nothing_changes(self):
        for card in (keystroke_card(), gesture_card(selected="pan")):
            data = settings([assignment(THUMB, card)])
            before = json.dumps(data)

            with self.assertRaisesRegex(KeyError, "Custom gestures"):
                bind_easy_switch_to_gesture(data, THUMB, "left", self.CARD)
            self.assertEqual(before, json.dumps(data))


class PluginActionsTests(unittest.TestCase):
    def test_feature_flag_is_added_to_the_cached_flags_once(self):
        cache = {"region": "ES", "featureFlags": ["some_other_flag"]}

        enable_plugin_actions_flag(cache)
        enable_plugin_actions_flag(cache)

        self.assertEqual({"region": "ES", "featureFlags": ["some_other_flag", "lps_beta_integration_enabled"]}, cache)

    def test_beta_feature_is_enabled_and_other_beta_features_are_kept(self):
        data = settings([])
        data["beta_testing_features"] = {"actionpicker": {"enabled": False}}

        enable_plugin_actions_beta(data)

        self.assertEqual({"actionpicker": {"enabled": False}, "lps_integration": True}, data["beta_testing_features"])

    def test_beta_feature_is_enabled_when_settings_have_no_beta_features_yet(self):
        data = settings([])

        enable_plugin_actions_beta(data)

        self.assertEqual({"lps_integration": True}, data["beta_testing_features"])

    def test_beta_features_stored_as_json_text_stay_json_text(self):
        # Options+ rewrites the beta features as a JSON string once it has read them.
        data = settings([])
        data["beta_testing_features"] = '{"lps_integration":false,"uap":false}'

        enable_plugin_actions_beta(data)

        self.assertEqual({"lps_integration": True, "uap": False}, json.loads(data["beta_testing_features"]))


def device_record(model, device_type):
    return {"deviceModel": model, "deviceType": device_type, "slotPrefix": f"some-device-{model}"}


class MiceTests(unittest.TestCase):
    def test_lists_the_models_of_the_mice_options_has_seen(self):
        data = settings([])
        data["ever_connected_devices"] = {"devices": [device_record("2b042", "MOUSE"),
                                                      device_record("2b378", "KEYBOARD"),
                                                      device_record("40a2", "MOUSE")]}

        self.assertEqual(["2b042", "40a2"], mice(data))

    def test_no_devices_seen_means_no_mice(self):
        self.assertEqual([], mice(settings([])))


class SmartActionsTests(unittest.TestCase):
    def test_one_smart_action_per_channel_each_running_its_easy_switch_card(self):
        actions = easy_switch_smart_actions(["2b042"], platform="WIN")

        self.assertEqual(["Easy-Switch to channel 1", "Easy-Switch to channel 2", "Easy-Switch to channel 3"],
                         [action["name"] for action in actions])
        for channel, action in enumerate(actions, start=1):
            self.assertEqual([easy_switch_card("2b042", channel)], action["cards"])
            self.assertEqual("WIN", action["platform"])

    def test_names_say_which_mouse_when_there_are_several(self):
        actions = easy_switch_smart_actions(["2b042", "40a2"], platform="WIN")

        self.assertEqual(6, len(actions))
        self.assertEqual("Easy-Switch 40a2 to channel 2", actions[4]["name"])

    def test_ids_are_the_same_on_every_run_and_differ_between_actions(self):
        first = [action["id"] for action in easy_switch_smart_actions(["2b042"], platform="WIN")]
        again = [action["id"] for action in easy_switch_smart_actions(["2b042"], platform="WIN")]

        self.assertEqual(first, again)
        self.assertEqual(3, len(set(first)))

    def test_adding_to_an_empty_store_creates_the_list(self):
        macros = {"macro_infos": {}, "macros_settings_transferred": True}
        actions = easy_switch_smart_actions(["2b042"], platform="WIN")

        add_smart_actions(macros, actions)

        self.assertEqual(actions, macros["macro_infos"]["macroInfos"])
        self.assertTrue(macros["macros_settings_transferred"])

    def test_adding_again_replaces_instead_of_duplicating_and_keeps_other_smart_actions(self):
        own = {"id": "087f063f", "name": "Work Mode", "cards": []}
        macros = {"macro_infos": {"macroInfos": [own]}}
        add_smart_actions(macros, easy_switch_smart_actions(["2b042"], platform="WIN"))
        renamed = easy_switch_smart_actions(["2b042"], platform="WIN")
        renamed[0]["name"] = "renamed"

        add_smart_actions(macros, renamed)

        stored = macros["macro_infos"]["macroInfos"]
        self.assertEqual(4, len(stored))
        self.assertIn(own, stored)
        self.assertIn("renamed", [action["name"] for action in stored])


class SlotsTests(unittest.TestCase):
    def test_lists_button_slots_with_what_they_do(self):
        data = settings([assignment(THUMB, keystroke_card()),
                         {"card": {"id": "x", "name": "Mouse"}, "cardId": "x", "slotId": "mx-master-4-2b042_mouse_settings",
                          "tags": ["UI_PAGE_POINTER"]}])

        self.assertEqual([(THUMB, "ASSIGNMENT_NAME_KEYBOARD_SHORTCUT")], slots(data))


if __name__ == "__main__":
    unittest.main()
