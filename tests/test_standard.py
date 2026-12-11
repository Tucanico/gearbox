import tempfile
import unittest
from pathlib import Path

from gearbox import standard
from gearbox.hw import Reader
from test_hw import build_tree


class StandardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        build_tree(Path(tmp.name))
        self.snap = Reader(tmp.name).read()

    def test_current_values_are_in_the_helpers_terms(self):
        self.assertEqual(standard.current(self.snap, thermald=True), {
            "mode": "balanced", "pl1": "35", "pl2": "30", "conservation_mode": "1", "fn_lock": "0",
            "usb_charging": "1", "kbd_backlight": "1", "thermald": "on"})
        self.assertNotIn("thermald", standard.current(self.snap, thermald=None))

    def test_every_standard_value_is_one_the_helper_takes(self):
        self.assertEqual(set(standard.STANDARD), set(standard.current(self.snap, thermald=False)))

    def test_reset_changes_only_what_differs(self):
        values = standard.current(self.snap, thermald=False)
        self.assertEqual(standard.reset(("mode", "pl1", "pl2"), values, {}),
                         [("mode", "performance"), ("pl1", "90"), ("pl2", "90")])
        self.assertEqual(standard.reset(("conservation_mode",), values, {}), [])
        self.assertEqual(standard.reset(("fn_lock", "kbd_backlight", "usb_charging"), values, {}),
                         [("kbd_backlight", "0")])

    def test_a_setting_this_laptop_lacks_is_left_alone(self):
        values = standard.current(self.snap, thermald=None)
        self.assertEqual(standard.reset(("thermald",), values, {}), [])

    def test_turning_thermald_off_puts_the_limits_back(self):
        values = standard.current(self.snap, thermald=True)
        self.assertEqual(standard.reset(("thermald",), values, {}),
                         [("thermald", "off"), ("pl1", "90"), ("pl2", "90")])
        self.assertEqual(standard.limits_back(values, {"pl1": "80"}), [("pl1", "80"), ("pl2", "90")])

    def test_undo_puts_back_the_old_values_newest_first(self):
        values = standard.current(self.snap, thermald=True)
        changes = standard.reset(("thermald",), values, {})
        self.assertEqual(standard.undo(changes, values), [("pl2", "30"), ("pl1", "35"), ("thermald", "on")])


if __name__ == "__main__":
    unittest.main()
