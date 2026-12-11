"""Read-only view of the laptop's settings and sensors.

Every path is relative to `root` so the tests can point it at a fake tree; the app uses "/".
"""
import json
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
KEPT = "etc/gearbox/settings.json"

# The sliders set the MMIO RAPL limits, the ones that actually hold the CPU back here; the firmware's own PL1/PL2
# can't be written outside Custom mode, which this laptop never reaches, but they give the allowed range.
LIMITS = {"pl1": ("ppt_pl1_spl", 0), "pl2": ("ppt_pl2_sppt", 1)}
MMIO_ZONE = "intel-rapl-mmio:0"
SWITCHES = ("conservation_mode", "fn_lock", "usb_charging")
RAPL_ZONES = ("intel-rapl:0", MMIO_ZONE)


@dataclass
class Limit:
    value: int
    min: int
    max: int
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
    kept: dict[str, str] = field(default_factory=dict)


class Reader:
    def __init__(self, root="/"):
        self.root = Path(root)

    def read(self):
        s = Snapshot()
        s.profile = self.profile()
        s.profiles = (self._text(PROFILE_CHOICES) or "").split()
        for key, (attr, constraint) in LIMITS.items():
            limit = self._limit(attr, constraint)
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
        s.kept = self._kept()
        return s

    def profile(self):
        """Only the mode: what the tray re-reads every few seconds, without the rest of the snapshot."""
        return self._text(PROFILE)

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

    def _limit(self, attr, constraint):
        microwatts = self._int(f"{POWERCAP}/{MMIO_ZONE}/constraint_{constraint}_power_limit_uw")
        bounds = [self._int(f"{FW_ATTRS}/{attr}/{name}") for name in ("min_value", "max_value", "scalar_increment")]
        if microwatts is None or None in bounds:
            return None
        return Limit(round(microwatts / 1_000_000), *bounds)

    def _kept(self):
        # Written by the root helper, readable by everyone: the settings applied again at boot, with their values.
        try:
            data = json.loads(self._text(KEPT) or "{}")
        except ValueError:
            return {}
        if not isinstance(data, dict):
            return {}
        return {name: value for name, value in data.items() if isinstance(value, str)}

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
