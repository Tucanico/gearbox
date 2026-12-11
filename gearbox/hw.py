"""Read-only view of the laptop's settings and sensors.

Every path is relative to `root` so the tests can point it at a fake tree; the app uses "/".
"""
from dataclasses import dataclass, field
from pathlib import Path

PROFILE = "sys/firmware/acpi/platform_profile"
PROFILE_CHOICES = "sys/firmware/acpi/platform_profile_choices"
FW_ATTRS = "sys/class/firmware-attributes/lenovo-wmi-other-0/attributes"
IDEAPAD = "sys/bus/platform/devices/VPC2004:00"
KBD_LED = "sys/class/leds/platform::kbd_backlight"
HWMON = "sys/class/hwmon"
BATTERY = "sys/class/power_supply/BAT0"
CHARGER = "sys/class/power_supply/ADP0"
POWERCAP = "sys/class/powercap"
CPUS = "sys/devices/system/cpu"

LIMIT_ATTRS = {"pl1": "ppt_pl1_spl", "pl2": "ppt_pl2_sppt"}
SWITCHES = ("conservation_mode", "fn_lock", "usb_charging")
RAPL_ZONES = ("intel-rapl:0", "intel-rapl-mmio:0")


@dataclass
class Limit:
    value: int
    min: int
    max: int
    default: int
    step: int


@dataclass
class Snapshot:
    profile: str | None = None
    profiles: list[str] = field(default_factory=list)
    limits: dict[str, Limit] = field(default_factory=dict)
    switches: dict[str, bool] = field(default_factory=dict)
    backlight: int | None = None
    backlight_max: int | None = None
    battery: int | None = None
    battery_status: str | None = None
    charger: bool | None = None
    cpu_temp: float | None = None
    fans: list[int] = field(default_factory=list)
    cpu_mhz: int | None = None
    rapl_long: float | None = None
    rapl_short: float | None = None


class Reader:
    def __init__(self, root="/"):
        self.root = Path(root)

    def read(self):
        s = Snapshot()
        s.profile = self._text(PROFILE)
        s.profiles = (self._text(PROFILE_CHOICES) or "").split()
        for key, attr in LIMIT_ATTRS.items():
            limit = self._limit(f"{FW_ATTRS}/{attr}")
            if limit is not None:
                s.limits[key] = limit
        for name in SWITCHES:
            value = self._int(f"{IDEAPAD}/{name}")
            if value is not None:
                s.switches[name] = value == 1
        s.backlight = self._int(f"{KBD_LED}/brightness")
        s.backlight_max = self._int(f"{KBD_LED}/max_brightness")
        s.battery = self._int(f"{BATTERY}/capacity")
        s.battery_status = self._text(f"{BATTERY}/status")
        online = self._int(f"{CHARGER}/online")
        s.charger = None if online is None else online == 1
        s.cpu_temp = self._cpu_temp()
        s.fans = self._fans()
        s.cpu_mhz = self._cpu_mhz()
        s.rapl_long, s.rapl_short = self._rapl()
        return s

    def _text(self, rel):
        try:
            return (self.root / rel).read_text().strip()
        except (OSError, UnicodeDecodeError):
            return None

    def _int(self, rel):
        try:
            return int(self._text(rel))
        except (TypeError, ValueError):
            return None

    def _limit(self, rel):
        values = [self._int(f"{rel}/{name}") for name in
                  ("current_value", "min_value", "max_value", "default_value", "scalar_increment")]
        return None if None in values else Limit(*values)

    def _hwmon(self, name):
        # hwmonN numbers follow probe order, which changes between boots: find the folder by its name.
        try:
            folders = sorted((self.root / HWMON).iterdir())
        except OSError:
            return None
        for folder in folders:
            if self._text(folder / "name") == name:
                return folder
        return None

    def _cpu_temp(self):
        folder = self._hwmon("coretemp")
        if folder is None:
            return None
        for label in sorted(folder.glob("temp*_label")):
            if self._text(label) == "Package id 0":
                value = self._int(label.with_name(label.name.replace("_label", "_input")))
                return None if value is None else value / 1000
        return None

    def _fans(self):
        folder = self._hwmon("lenovo_wmi_other")
        if folder is None:
            return []
        speeds = (self._int(path) for path in sorted(folder.glob("fan*_input")))
        return [speed for speed in speeds if speed is not None]

    def _cpu_mhz(self):
        freqs = (self._int(path) for path in (self.root / CPUS).glob("cpu[0-9]*/cpufreq/scaling_cur_freq"))
        khz = [f for f in freqs if f is not None]
        return round(sum(khz) / len(khz) / 1000) if khz else None

    def _rapl(self):
        # On this laptop the MMIO zone held the CPU at 35 W while the MSR zone read 145 W with enabled=0,
        # so only enabled zones count, and the lowest limit among them is the one in force.
        lowest = {}
        for zone in RAPL_ZONES:
            base = f"{POWERCAP}/{zone}"
            if self._int(f"{base}/enabled") != 1:
                continue
            for i in range(3):
                name = self._text(f"{base}/constraint_{i}_name")
                microwatts = self._int(f"{base}/constraint_{i}_power_limit_uw")
                if name in ("long_term", "short_term") and microwatts:
                    lowest[name] = min(lowest.get(name, microwatts), microwatts)
        watts = {name: uw / 1_000_000 for name, uw in lowest.items()}
        return watts.get("long_term"), watts.get("short_term")
