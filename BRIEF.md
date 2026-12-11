# Gearbox: build brief

Gearbox is a small GNOME desktop app for the laptop's hardware settings: the power mode (what Fn+Q or Lenovo
Vantage switch on Windows), CPU power limits, battery charge limit and a few switches. Linux already exposes all of
them through the kernel's Lenovo drivers, but nothing on the desktop gives them a face. This brief says what is on
the machine, what to build, and the rules for building it. The project folder is `~/Coding/Projects/gearbox`, a new
git repo.

## The machine (checked 11 Dec 2026)

- Lenovo Legion Pro 5 16IAX10H (DMI product `83LU`), Intel CPU, Ubuntu 26.04.1 LTS, GNOME Shell 50.1, kernel
  7.0.0-48-generic.
- Python 3.14.4, python3-gi 3.56.2, GTK 4.22.4, libadwaita 1.9.1, pkexec/polkitd 127. All installed.
- TLP 1.8.0 (enabled), thermald 2.5.11 (enabled, active). power-profiles-daemon is not installed: that is why GNOME
  has no Power Mode menu. The `ubuntu-appindicators` extension is enabled (tray icons work).
- Kernel drivers loaded: `lenovo_wmi_gamezone`, `lenovo_wmi_other`, `lenovo_wmi_events`, `lenovo_wmi_hotkey_utilities`,
  `lenovo_wmi_capdata`, `ideapad_laptop`.

### What can be read and set

Values as found on 11 Dec, on battery, in Performance mode. Read ranges from the files; hardcode nothing.

| Setting | Path | Values |
|---|---|---|
| Power mode | `/sys/firmware/acpi/platform_profile` (also `/sys/class/platform-profile/platform-profile-0/`, name `lenovo-wmi-gamezone`) | `low-power` (Quiet), `balanced`, `performance`, `max-power` (Extreme), `custom`; now `performance` |
| CPU sustained limit (PL1) | `/sys/class/firmware-attributes/lenovo-wmi-other-0/attributes/ppt_pl1_spl/` (`current_value`, `min_value`, `max_value`, `default_value`, `scalar_increment`, `display_name`) | 50-135 W, now 70, default 70 |
| CPU boost limit (PL2) | `.../attributes/ppt_pl2_sppt/` | 60-210 W, now 125 |
| Battery conservation (charge stops ~80%) | `/sys/bus/platform/devices/VPC2004:00/conservation_mode` | 0/1, now 1 |
| Fn lock | `.../VPC2004:00/fn_lock` | 0/1, now 0 |
| USB charging while off | `.../VPC2004:00/usb_charging` | 0/1, now 1 |
| Camera power | `.../VPC2004:00/camera_power` | now 0; meaning not checked |
| Fan mode | `.../VPC2004:00/fan_mode` | now 0; effect on a Legion not known |
| Keyboard backlight | `/sys/class/leds/platform::kbd_backlight/` | 0-2, now 0; settable without root through UPower's `KbdBacklight` D-Bus interface |
| Fans (read only) | hwmon named `lenovo_wmi_other` (find it by `name`; the hwmonN number changes): `fan1_input`, `fan2_input`, `fan*_target`, `fan*_min`, `fan*_max` | 2100 rpm each |
| Temperatures (read only) | hwmon `coretemp` | |
| Battery, charger (read only) | `/sys/class/power_supply/BAT0/` (capacity, status), `ADP0/online` | |
| CPU power limits (RAPL) | `/sys/class/powercap/intel-rapl:0/constraint_0_power_limit_uw`, `constraint_1_...` | now 145 W / 210 W |
| CPU energy preference | `/sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference` | now `balance_power` (TLP, on battery) |

### Known trouble: the power limit after a reboot

After a reboot, thermald has more than once held the CPU at 35/30 W (about 1.3 GHz). The user's manual fix is: stop
thermald, set the limit to 90 W, Performance mode. That gives 90/90 W and 4.2-4.4 GHz until the next reboot. Ask the
user for the exact commands. How RAPL, the firmware's PL1/PL2 and thermald interact on this model is not known. Find
out, report it, and agree a fix with the user before building it into Gearbox. Making it stick across reboots is one
of the main reasons for the app.

TLP 1.8 can set the platform profile and the energy preference on every plug/unplug (`PLATFORM_PROFILE_ON_AC/ON_BAT`,
`CPU_ENERGY_PERF_POLICY_ON_AC/ON_BAT`; all at their defaults: nothing set in `/etc/tlp.conf` or `/etc/tlp.d/`, which holds only the template). On
battery on 11 Dec the profile was still `performance`, so check what this version really does before deciding.

## What to build (first version)

1. **The window** (`gearbox`, Python, GTK 4 + libadwaita, in the app grid through a `.desktop` file in
   `~/.local/share/applications`):
   - Mode: the five modes as one choice, showing the current one. Fn+Q changes it from the firmware side, so re-read
     it every 2 s or so while the window is open.
   - Power limits: PL1 and PL2 sliders with their ranges from sysfs; enabled only where the firmware accepts them
     (probably Custom mode only; test).
   - Battery: conservation mode on/off, charge level, charger plugged or not.
   - Keyboard: Fn lock, backlight level.
   - Other: USB charging while off; camera power and fan mode only if testing shows what they do.
   - Status: CPU temperature, fan speeds, the RAPL limits in force, average CPU MHz.
   - Advanced: thermald on/off, if the reboot fix needs it.
   - "Keep after reboot" per setting, or one save button: the user decides.
2. **The root helper** (`gearbox-helper`, installed root-owned in `/usr/local/libexec/`, run through `pkexec`):
   - A fixed table of settings: name, path, allowed values (an enum, or an integer range read from the `min_value`
     and `max_value` files). It refuses anything else. No path, file name or shell text ever comes from its
     arguments.
   - `gearbox-helper set <name> <value>`, `gearbox-helper save`, `gearbox-helper apply` (applies the saved
     settings).
   - Saved settings in `/etc/gearbox/settings.json`, root-owned.
   - Logs each change to the journal.
   - Keep the logic in a module that takes the sysfs root as a parameter. Tests point it at a fake tree in a temp
     folder; the installed helper always uses `/`. No environment variable or option changes the root in the
     installed helper.
3. **polkit**: an action file (id `dev.tucanico.gearbox.helper`, `org.freedesktop.policykit.exec.path` set to the
   helper). Ask the user: no password (`allow_active` `yes`: any program running as the user could then change
   these settings) or a password remembered for a while (`auth_admin_keep`).
4. **At boot**: `gearbox-apply.service`, a oneshot that runs `gearbox-helper apply`, ordered after `tlp.service` and
   `thermald.service`. Re-apply on plug/unplug too (a udev rule on `power_supply`) if TLP turns out to overwrite the
   choices.
5. **install.sh / uninstall.sh**: copy the helper, the polkit file and the unit with explicit owners and modes, enable
   the unit; the uninstaller removes all of it. The user runs these with sudo.

Later, not now: a tray menu (AppIndicator) for switching modes without opening the window.

## Rules for this build

- Read `~/.claude/coding-rules.md` first and follow it with `~/.claude/CLAUDE.md`.
- Anything that needs root (writing to sysfs, systemctl, installing into `/usr` or `/etc`, editing TLP's config) is
  done by the user: write the commands or the script, say what each does, and let the user run it. Reading sysfs is
  fine.
- Use only the kernel's own interfaces listed above. No kernel modules (no LenovoLegionLinux driver), no EC or MSR
  writes, no fan curves.
- Test each control on this laptop before showing it in the app; leave out the ones that do nothing, and say which.
- The power limits never go outside the firmware's own min and max.
- Filen backup: `~/Coding` is uploaded by a one-way sync that keeps no executable bits. Propose
  `git config core.fileMode false` for the repo, and check `~/Coding/.filenignore` against anything rebuildable the
  project adds (for example a virtual environment); propose the lines, don't edit the file.
- No AI attribution in commits.
- Questions for the user before building: the polkit choice (step 3), how to treat thermald, how to treat TLP.

## Done when

1. Gearbox opens from the app grid and every value it shows matches the files.
2. Each mode can be chosen; the file changes and the power button's light changes colour (the user looks).
3. A Fn+Q change shows in the window within a few seconds.
4. In Custom mode, new PL1/PL2 values are taken by the firmware, and under load the CPU's power follows them.
5. Conservation mode switches; the battery stops near 80% (the user checks later).
6. After a reboot the saved settings are back, with no 35 W cap: the RAPL limits and the MHz under load show it.
7. Plugging and unplugging the charger does what the user agreed with TLP.
8. Unit tests, run without root on a fake sysfs tree, show the helper refuses unknown settings, values out of
   range and anything that looks like a path.
9. uninstall.sh leaves no file behind.
