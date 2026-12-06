import unittest

from easy_switch_button import (bind_easy_switch, device_of, easy_switch_card, enable_plugin_actions_beta,
                                enable_plugin_actions_flag, slots)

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


class DeviceOfTests(unittest.TestCase):
    def test_device_id_is_the_end_of_the_slots_device_part(self):
        self.assertEqual("2b042", device_of(THUMB))


class BindTests(unittest.TestCase):
    def test_binds_the_slot_in_every_profile_that_has_it(self):
        data = settings([assignment(THUMB, keystroke_card())], [assignment(THUMB, keystroke_card())])
        card = easy_switch_card(device="2b042", channel=2)

        replaced = bind_easy_switch(data, THUMB, card)

        self.assertEqual(2, replaced)
        for key in data["profile_keys"]:
            bound = data[key]["assignments"][0]
            self.assertEqual(card, bound["card"])
            self.assertEqual(card["id"], bound["cardId"])
            self.assertEqual(THUMB, bound["slotId"])

    def test_leaves_other_slots_alone(self):
        other = assignment("mx-master-4-2b042_c83", keystroke_card())
        data = settings([assignment(THUMB, keystroke_card()), other])

        bind_easy_switch(data, THUMB, easy_switch_card(device="2b042", channel=2))

        self.assertEqual(keystroke_card(), data["profile-0"]["assignments"][1]["card"])

    def test_unknown_slot_is_refused_and_nothing_changes(self):
        data = settings([assignment(THUMB, keystroke_card())])

        with self.assertRaises(KeyError):
            bind_easy_switch(data, "mx-master-4-2b042_c999", easy_switch_card(device="2b042", channel=2))
        self.assertEqual(keystroke_card(), data["profile-0"]["assignments"][0]["card"])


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

        self.assertEqual({"actionpicker": {"enabled": False}, "lps_integration": {"enabled": True}},
                         data["beta_testing_features"])

    def test_beta_feature_is_enabled_when_settings_have_no_beta_features_yet(self):
        data = settings([])

        enable_plugin_actions_beta(data)

        self.assertEqual({"lps_integration": {"enabled": True}}, data["beta_testing_features"])


class SlotsTests(unittest.TestCase):
    def test_lists_button_slots_with_what_they_do(self):
        data = settings([assignment(THUMB, keystroke_card()),
                         {"card": {"id": "x", "name": "Mouse"}, "cardId": "x", "slotId": "mx-master-4-2b042_mouse_settings",
                          "tags": ["UI_PAGE_POINTER"]}])

        self.assertEqual([(THUMB, "ASSIGNMENT_NAME_KEYBOARD_SHORTCUT")], slots(data))


if __name__ == "__main__":
    unittest.main()
