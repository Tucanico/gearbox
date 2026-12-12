import importlib.machinery
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gearbox import standard
from test_hw import build_tree

HELPER_FILE = Path(__file__).resolve().parent.parent / "helper" / "gearbox-helper"
_loader = importlib.machinery.SourceFileLoader("gearbox_helper", str(HELPER_FILE))
helper = importlib.util.module_from_spec(importlib.util.spec_from_loader("gearbox_helper", _loader))
_loader.exec_module(helper)

MMIO = "sys/class/powercap/intel-rapl-mmio:0"


class HelperTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        build_tree(self.root)
        self.commands = []
        # Keep the tests out of the real journal.
        patcher = mock.patch.object(helper.syslog, "syslog")
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_command(self, args, **_kwargs):
        self.commands.append(args)

    def set(self, name, value):
        return helper.cmd_set(self.root, [(name, value)], self.run_command)

    def read(self, rel):
        return (self.root / rel).read_text()

    def plug_in(self):
        (self.root / "sys/class/power_supply/ADP0/online").write_text("1\n")

    def saved(self):
        return json.loads(self.read(helper.SAVED))

    def test_unknown_settings_are_refused(self):
        for name in ("brightness", "../pl1", "/sys/class/powercap/intel-rapl-mmio:0", "pl1/../mode", "SETTINGS", ""):
            with self.subTest(name=name), self.assertRaises(helper.Refused):
                self.set(name, "1")

    def test_values_outside_the_firmware_range_are_refused(self):
        for name, value in (("pl1", "49"), ("pl1", "136"), ("pl2", "59"), ("pl2", "211"), ("kbd_backlight", "3")):
            with self.subTest(name=name, value=value), self.assertRaises(helper.Refused):
                self.set(name, value)
        self.assertEqual(self.read(f"{MMIO}/constraint_0_power_limit_uw").strip(), "35000000")

    def test_anything_like_a_path_or_odd_number_is_refused(self):
        for value in ("../../etc/shadow", "/etc/passwd", "90/../1", "90\n", " 90", "9e1", "-5", "0x5a", "٩٠", "", "90 W"):
            with self.subTest(value=value), self.assertRaises(helper.Refused):
                self.set("pl1", value)
        for value in ("../performance", "performance\n", "PERFORMANCE", "1"):
            with self.subTest(value=value), self.assertRaises(helper.Refused):
                self.set("mode", value)

    def test_custom_and_unoffered_modes_are_refused(self):
        with self.assertRaises(helper.Refused):
            self.set("mode", "custom")
        (self.root / helper.PROFILE_CHOICES).write_text("low-power balanced performance\n")
        with self.assertRaises(helper.Refused):
            self.set("mode", "max-power")
        self.set("mode", "performance")
        self.assertEqual(self.read(helper.PROFILE), "performance")

    def test_limits_are_written_in_microwatts(self):
        self.set("pl1", "90")
        self.set("pl2", "210")
        self.assertEqual(self.read(f"{MMIO}/constraint_0_power_limit_uw"), "90000000")
        self.assertEqual(self.read(f"{MMIO}/constraint_1_power_limit_uw"), "210000000")

    def test_a_limit_goes_only_to_the_constraint_it_names(self):
        (self.root / MMIO / "constraint_0_name").write_text("short_term\n")
        with self.assertRaises(helper.Refused):
            self.set("pl1", "90")

    def test_switches(self):
        self.set("fn_lock", "1")
        self.assertEqual(self.read("sys/bus/platform/devices/VPC2004:00/fn_lock"), "1")
        with self.assertRaises(helper.Refused):
            self.set("fn_lock", "2")

    def test_several_settings_in_one_call_go_in_order(self):
        helper.cmd_set(self.root, [("thermald", "off"), ("pl1", "90"), ("pl2", "90")], self.run_command)
        self.assertEqual(self.commands, [[helper.SYSTEMCTL, "disable", "--now", "thermald.service"]])
        self.assertEqual(self.read(f"{MMIO}/constraint_0_power_limit_uw"), "90000000")
        self.assertEqual(self.read(f"{MMIO}/constraint_1_power_limit_uw"), "90000000")

    def test_one_refused_value_changes_nothing(self):
        for bad in (("pl2", "500"), ("brightness", "1")):
            with self.subTest(bad=bad), self.assertRaises(helper.Refused):
                helper.cmd_set(self.root, [("thermald", "off"), ("pl1", "90"), bad], self.run_command)
        (self.root / MMIO / "constraint_1_name").write_text("long_term\n")
        with self.assertRaises(helper.Refused):
            helper.cmd_set(self.root, [("fn_lock", "1"), ("pl2", "90")], self.run_command)
        self.assertEqual(self.commands, [])
        self.assertEqual(self.read(f"{MMIO}/constraint_0_power_limit_uw").strip(), "35000000")
        self.assertEqual(self.read("sys/bus/platform/devices/VPC2004:00/fn_lock").strip(), "0")

    def test_set_needs_whole_pairs(self):
        with mock.patch("sys.stderr"):
            self.assertEqual(helper.main(["set"]), 2)
            self.assertEqual(helper.main(["set", "pl1"]), 2)
            self.assertEqual(helper.main(["set", "fn_lock", "1", "pl1"]), 2)

    def test_thermald_goes_through_systemctl_and_cant_be_kept(self):
        self.set("thermald", "off")
        self.set("thermald", "on")
        self.assertEqual(self.commands, [
            [helper.SYSTEMCTL, "disable", "--now", "thermald.service"],
            [helper.SYSTEMCTL, "enable", "--now", "thermald.service"],
        ])
        with self.assertRaises(helper.Refused):
            helper.cmd_keep(self.root, "thermald")

    def test_a_value_outside_the_range_cant_be_kept(self):
        with self.assertRaises(helper.Refused):
            helper.cmd_keep(self.root, "pl1")  # 35 W in the fake tree, as thermald left it
        self.assertFalse((self.root / helper.SAVED).exists())

    def test_keep_set_apply_forget(self):
        self.set("pl1", "70")
        helper.cmd_keep(self.root, "pl1")
        self.assertEqual(self.saved(), {"pl1": "70"})
        self.set("pl1", "90")
        self.assertEqual(self.saved(), {"pl1": "90"})
        (self.root / MMIO / "constraint_0_power_limit_uw").write_text("35000000\n")  # as thermald left it
        self.assertEqual(helper.cmd_apply(self.root, self.run_command), [])
        self.assertEqual(self.read(f"{MMIO}/constraint_0_power_limit_uw"), "90000000")
        helper.cmd_forget(self.root, "pl1")
        self.assertEqual(self.saved(), {})

    def test_saved_file_is_readable_by_everyone(self):
        helper.cmd_keep(self.root, "fn_lock")
        self.assertEqual((self.root / helper.SAVED).stat().st_mode & 0o777, 0o644)

    def test_apply_puts_the_mode_first_and_the_limits_last(self):
        (self.root / "etc/gearbox").mkdir(parents=True)
        (self.root / helper.SAVED).write_text(json.dumps({"pl2": "200", "pl1": "90", "fn_lock": "1", "mode": "performance"}))
        order = []
        with mock.patch.object(helper, "_write", lambda _root, name, _value, _run: order.append(name)):
            helper.cmd_apply(self.root, self.run_command)
        self.assertEqual(order, ["mode", "fn_lock", "pl1", "pl2"])

    def test_apply_skips_a_bad_value_and_goes_on(self):
        (self.root / "etc/gearbox").mkdir(parents=True)
        (self.root / helper.SAVED).write_text(json.dumps({"pl1": "500", "fn_lock": "1", "thermald": "on"}))
        self.assertEqual(helper.cmd_apply(self.root, self.run_command), ["pl1"])
        self.assertEqual(self.read("sys/bus/platform/devices/VPC2004:00/fn_lock"), "1")
        self.assertEqual(self.commands, [])

    def test_on_battery_the_firmwares_limits_stay(self):
        self.assertEqual(helper.cmd_limits(self.root, self.run_command), "on battery: the firmware's limits stay")
        self.assertEqual(self.read(f"{MMIO}/constraint_0_power_limit_uw").strip(), "35000000")

    def test_limits_go_back_to_standard(self):
        self.plug_in()
        self.assertEqual(helper.cmd_limits(self.root, self.run_command),
                         "limits put back: pl1 35 -> 90 W, pl2 30 -> 90 W")
        self.assertEqual(self.read(f"{MMIO}/constraint_0_power_limit_uw"), "90000000")
        self.assertEqual(self.read(f"{MMIO}/constraint_1_power_limit_uw"), "90000000")
        self.assertEqual(helper.cmd_limits(self.root, self.run_command), "limits already in place")

    def test_limits_go_back_to_their_kept_values(self):
        self.set("pl1", "70")
        helper.cmd_keep(self.root, "pl1")
        (self.root / MMIO / "constraint_0_power_limit_uw").write_text("35000000\n")  # as the firmware leaves it
        self.plug_in()
        helper.cmd_limits(self.root, self.run_command)
        self.assertEqual(self.read(f"{MMIO}/constraint_0_power_limit_uw"), "70000000")
        self.assertEqual(self.read(f"{MMIO}/constraint_1_power_limit_uw"), "90000000")

    def test_the_helpers_standard_limits_are_the_apps(self):
        self.assertEqual(helper.STANDARD_LIMITS, {name: standard.STANDARD[name] for name in standard.LIMITS})

    def test_a_damaged_saved_file_counts_as_nothing_kept(self):
        (self.root / "etc/gearbox").mkdir(parents=True)
        (self.root / helper.SAVED).write_text("{")
        self.assertEqual(helper.load_saved(self.root), {})

    def test_the_command_line_has_no_way_to_change_the_root(self):
        self.assertEqual(helper.ROOT, Path("/"))
        with mock.patch("sys.stderr"):
            self.assertEqual(helper.main(["set", "pl1", "90", "--root", str(self.root)]), 2)
            self.assertEqual(helper.main(["apply", str(self.root)]), 2)
        self.assertEqual(self.read(f"{MMIO}/constraint_0_power_limit_uw").strip(), "35000000")


if __name__ == "__main__":
    unittest.main()
