import tempfile
import unittest
from pathlib import Path

from gearbox.hw import Reader


def write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{text}\n")


def build_tree(root):
    """A sysfs tree shaped like the Legion Pro 5's on 11 Dec 2026."""
    write(root, "sys/firmware/acpi/platform_profile", "balanced")
    write(root, "sys/firmware/acpi/platform_profile_choices", "low-power balanced performance max-power custom")
    attrs = "sys/class/firmware-attributes/lenovo-wmi-other-0/attributes"
    for attr, values in {"ppt_pl1_spl": (70, 50, 135, 70, 1), "ppt_pl2_sppt": (125, 60, 210, 125, 1)}.items():
        for name, value in zip(("current_value", "min_value", "max_value", "default_value", "scalar_increment"),
                               values):
            write(root, f"{attrs}/{attr}/{name}", value)
    ideapad = "sys/bus/platform/devices/VPC2004:00"
    write(root, f"{ideapad}/conservation_mode", 1)
    write(root, f"{ideapad}/fn_lock", 0)
    write(root, f"{ideapad}/usb_charging", 1)
    write(root, "sys/class/leds/platform::kbd_backlight/brightness", 1)
    write(root, "sys/class/leds/platform::kbd_backlight/max_brightness", 2)
    write(root, "sys/class/power_supply/BAT0/capacity", 29)
    write(root, "sys/class/power_supply/BAT0/status", "Discharging")
    write(root, "sys/class/power_supply/BAT0/type", "Battery")
    write(root, "sys/class/power_supply/ADP0/type", "Mains")
    write(root, "sys/class/power_supply/ADP0/online", 0)
    # Numbers deliberately unlike the real ones: the reader must find each folder by name.
    write(root, "sys/class/hwmon/hwmon1/name", "nvme")
    write(root, "sys/class/hwmon/hwmon2/name", "coretemp")
    write(root, "sys/class/hwmon/hwmon2/temp1_label", "Core 0")
    write(root, "sys/class/hwmon/hwmon2/temp1_input", 48000)
    write(root, "sys/class/hwmon/hwmon2/temp2_label", "Package id 0")
    write(root, "sys/class/hwmon/hwmon2/temp2_input", 63000)
    write(root, "sys/class/hwmon/hwmon9/name", "lenovo_wmi_other")
    write(root, "sys/class/hwmon/hwmon9/fan1_input", 2100)
    write(root, "sys/class/hwmon/hwmon9/fan2_input", 2200)
    for cpu, khz in enumerate((1_000_000, 2_000_000, 3_000_000)):
        write(root, f"sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_cur_freq", khz)
    rapl(root, "intel-rapl:0", enabled=0, long_uw=145_000_000, short_uw=210_000_000)
    rapl(root, "intel-rapl-mmio:0", enabled=1, long_uw=35_000_000, short_uw=30_000_000)


def rapl(root, zone, enabled, long_uw, short_uw):
    base = f"sys/class/powercap/{zone}"
    write(root, f"{base}/enabled", enabled)
    write(root, f"{base}/constraint_0_name", "long_term")
    write(root, f"{base}/constraint_0_power_limit_uw", long_uw)
    write(root, f"{base}/constraint_1_name", "short_term")
    write(root, f"{base}/constraint_1_power_limit_uw", short_uw)


class ReaderTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        build_tree(self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def test_mode_and_choices(self):
        snap = Reader(self.root).read()
        self.assertEqual(snap.profile, "balanced")
        self.assertEqual(snap.profiles, ["low-power", "balanced", "performance", "max-power", "custom"])

    def test_limits_are_the_mmio_values_within_the_firmware_range(self):
        limits = Reader(self.root).read().limits
        self.assertEqual((limits["pl1"].value, limits["pl1"].min, limits["pl1"].max), (35, 50, 135))
        self.assertEqual((limits["pl2"].value, limits["pl2"].min, limits["pl2"].max), (30, 60, 210))

    def test_kept_settings_come_from_the_helpers_file(self):
        self.assertEqual(Reader(self.root).read().kept, {})
        write(self.root, "etc/gearbox/settings.json", '{"pl1": "90", "fn_lock": "1"}')
        self.assertEqual(Reader(self.root).read().kept, {"pl1": "90", "fn_lock": "1"})
        write(self.root, "etc/gearbox/settings.json", "{")
        self.assertEqual(Reader(self.root).read().kept, {})

    def test_switches_backlight_battery(self):
        snap = Reader(self.root).read()
        self.assertEqual(snap.switches, {"conservation_mode": True, "fn_lock": False, "usb_charging": True})
        self.assertEqual((snap.backlight, snap.backlight_max), (1, 2))
        self.assertEqual((snap.battery, snap.battery_status, snap.charger), (29, "Discharging", False))

    def test_sensors_are_found_by_name_not_number(self):
        snap = Reader(self.root).read()
        self.assertEqual(snap.cpu_temp, 63.0)
        self.assertEqual(snap.fans, [2100, 2200])

    def test_cpu_clock_is_the_average(self):
        self.assertEqual(Reader(self.root).read().cpu_mhz, 2000)

    def test_power_limit_in_force_ignores_disabled_zones(self):
        snap = Reader(self.root).read()
        self.assertEqual((snap.rapl_long, snap.rapl_short), (35.0, 30.0))

    def test_power_limit_in_force_is_the_lowest_enabled(self):
        rapl(self.root, "intel-rapl:0", enabled=1, long_uw=25_000_000, short_uw=210_000_000)
        snap = Reader(self.root).read()
        self.assertEqual((snap.rapl_long, snap.rapl_short), (25.0, 30.0))

    def test_an_incomplete_limit_is_left_out(self):
        (self.root / "sys/class/firmware-attributes/lenovo-wmi-other-0/attributes/ppt_pl2_sppt/max_value").unlink()
        self.assertEqual(list(Reader(self.root).read().limits), ["pl1"])

    def test_an_empty_tree_reads_as_unknown(self):
        with tempfile.TemporaryDirectory() as empty:
            snap = Reader(empty).read()
        self.assertIsNone(snap.profile)
        self.assertEqual((snap.profiles, snap.limits, snap.switches, snap.fans), ([], {}, {}, []))
        self.assertIsNone(snap.cpu_temp)
        self.assertEqual((snap.rapl_long, snap.rapl_short), (None, None))


if __name__ == "__main__":
    unittest.main()
