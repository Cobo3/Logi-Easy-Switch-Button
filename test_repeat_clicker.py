import subprocess
import unittest
from pathlib import Path

AUTOHOTKEY = Path(r"C:\Program Files\AutoHotkey\v2\AutoHotkey64.exe")


@unittest.skipUnless(AUTOHOTKEY.exists(), "needs AutoHotkey v2")
class RepeatClickerTests(unittest.TestCase):
    """What repeat_clicker_test.ahk recorded: D for each press of the mouse button, U for each release."""

    @classmethod
    def setUpClass(cls):
        script = Path(__file__).with_name("repeat_clicker_test.ahk")
        run = subprocess.run([str(AUTOHOTKEY), "/ErrorStdOut", str(script)], capture_output=True, text=True, timeout=30)
        cls.events = dict(line.split(": ") for line in run.stdout.splitlines())
        assert cls.events, run.stderr

    def test_a_tap_is_one_whole_click(self):
        self.assertEqual("DU", self.events["tap"])

    def test_holding_clicks_repeatedly_and_ends_released(self):
        self.assertRegex(self.events["hold"], r"^(DU){5,9}$")

    def test_key_repeat_does_not_add_clicks(self):
        self.assertEqual("DU", self.events["key repeat"])

    def test_a_real_click_stops_it_and_keeps_the_button_down_for_the_user(self):
        self.assertEqual("D", self.events["real click"])
        self.assertEqual("D", self.events["release after real click"])

    def test_it_can_be_held_again(self):
        self.assertEqual("DUDU", self.events["second hold"])


if __name__ == "__main__":
    unittest.main()
