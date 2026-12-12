# Hardware notes

What Gearbox controls on this laptop, which kernel files do it, and what testing showed. Checked on 11 Dec 2026.

## The machine

- Lenovo Legion Pro 5 16IAX10H (DMI product `83LU`), Intel Core Ultra 9 275HX (24 CPUs).
- Ubuntu 26.04.1 LTS, GNOME Shell 50.1, kernel 7.0.0-48-generic, Python 3.14.4, GTK 4.22, libadwaita 1.9.1.
- TLP 1.8.0 (enabled). thermald 2.5.11, turned off for good by `install.sh` (see below). power-profiles-daemon is not
  installed, which is why GNOME has no power mode menu.
- Lenovo drivers loaded: `lenovo_wmi_gamezone`, `lenovo_wmi_other`, `lenovo_wmi_events`, `lenovo_wmi_hotkey_utilities`,
  `lenovo_wmi_capdata`, `ideapad_laptop`.

## What Gearbox sets

| Setting | File | Values |
|---|---|---|
| Mode | `/sys/firmware/acpi/platform_profile` | `low-power` (Quiet), `balanced`, `performance`, `max-power` (Extreme) |
| Sustained limit (PL1) | `/sys/class/powercap/intel-rapl-mmio:0/constraint_0_power_limit_uw` (`long_term`, 32 s window) | microwatts, kept within 50 to 135 W |
| Boost limit (PL2) | `.../intel-rapl-mmio:0/constraint_1_power_limit_uw` (`short_term`) | microwatts, kept within 60 to 210 W |
| Conservation mode (charging stops near 80%) | `/sys/bus/platform/devices/VPC2004:00/conservation_mode` | 0/1 |
| Fn lock | `.../VPC2004:00/fn_lock` | 0/1 |
| USB charging while off | `.../VPC2004:00/usb_charging` | 0/1 |
| Keyboard backlight | `/sys/class/leds/platform::kbd_backlight/brightness` | 0 to 2; UPower's `KbdBacklight` D-Bus interface sets it without root |
| thermald | `thermald.service` | on/off (systemctl enable/disable) |

Read only: fans from the hwmon named `lenovo_wmi_other` (found by name, its number changes), CPU temperature from
the hwmon `coretemp` ("Package id 0"), battery from `/sys/class/power_supply/BAT0`, charger from `ADP0/online`.
`/sys/class/powercap/intel-rapl:0/energy_uj` (package energy) is readable by root only.

## Mode

- `custom` is offered by the driver, but writing it is refused (EINVAL), and Fn+Q never reaches it.
- Fn+Q cycles Quiet, Balanced and Performance only. Extreme can be written, and the power button's light changes.
- The firmware changes the mode with no event to listen to, so the window re-reads it every 2 s.

## Power limits

- The limit that counts is the MMIO RAPL zone `intel-rapl-mmio:0` (enabled). The MSR zone `intel-rapl:0` reads 145/210
  W with `enabled` 0 and never changed in any test.
- The firmware's own limits (`/sys/class/firmware-attributes/lenovo-wmi-other-0/attributes/ppt_pl1_spl` and
  `ppt_pl2_sppt`, default 70 and 125 W) can't be written outside Custom mode (EBUSY), and Custom can't be set. Their
  min and max are still the bounds Gearbox keeps the MMIO limits within.
- Under full load (24 busy loops, package power from `energy_uj`) with the limits at 75/90 W: 90 W at 45 to 50 s, 75 W
  at 100 to 110 s. The CPU follows both limits; PL2 holds until the 32 s average reaches PL1.
- Switching modes on the charger leaves the MMIO limits alone. So does plugging or unplugging the charger.
- On battery, switching to Performance sets PL1 to 35 W (PL2 stays), and it stays at 35 W after the charger goes back
  in. Seen twice on 11 Dec, both times with a switch to Performance on battery (in the morning, and at 12:56). Quiet
  and Balanced on battery (13:15) left it at 90 W, and so did plugging and unplugging alone (12:17). Extreme on
  battery is untested.
- Booting on battery leaves them at 35/30 W, with thermald off (12 Dec): the firmware sets them. Booting on the
  charger is untested.
- Gearbox leaves the firmware's limits on battery (it saves the battery), and on the charger puts them back with
  `gearbox-helper limits` (kept values, or the standard 90 W): at boot from `gearbox-apply.service`, and when the
  charger is plugged in from a udev rule.

## thermald

- The 35/30 W after reboots (about 1.3 GHz), the problem Gearbox was built for, was blamed on thermald. But on
  12 Dec, with thermald disabled, the limits were 35/30 W after booting on battery: the firmware sets them.
- Started on 11 Dec, it set PL1 to 75 W at once, and stopping it left PL1 there. So `install.sh` turns it off for
  good, and turning it off in Gearbox writes the limits back (to their kept values, or to the standard 90 W).
- It runs with `--adaptive` and logs every 4 s that it can't read `odvp8198` to `odvp8210` on `INTC1042:00`, which only
  has `odvp0` to `odvp5`.

## TLP 1.8

- `PLATFORM_PROFILE_ON_AC/ON_BAT` are unset, so TLP never changes the mode.
- On plug and unplug it sets the CPU energy preference (`balance_performance` on the charger, `balance_power` on
  battery). It doesn't touch the RAPL limits.

## Tested and left out

- `camera_power` and `fan_mode` (`VPC2004:00`): writes are accepted, but both read back 0 and nothing changes (the
  camera stays, the fans keep their speed).
- The firmware's own PL1/PL2 and the `custom` mode, as above.
