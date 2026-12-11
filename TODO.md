# TODO

- Decide with the user how to treat thermald: starting it lowers the MMIO PL1 (90 to 75 W on AC, 11 Dec). Not yet
  shown that it also set this morning's 35/30 W (probably on battery)
- Find whether Custom mode can be reached (Fn+Q?): the firmware's PL1/PL2 refuse writes outside Custom (EBUSY) and
  writing "custom" to platform_profile is refused (EINVAL). If not reachable, decide what the PL1/PL2 sliders control
- The 35 W PL1 after the first fix run on battery (11 Dec) is unexplained: a mode switch on AC didn't reset it
- Wi-Fi: three of the five connections in networks.json don't exist in NetworkManager; create them if the user wants
- Test camera_power and fan_mode; add them to the window only if they do something
- Root helper (`gearbox-helper`): fixed settings table, `set`, `save`, `apply`, `/etc/gearbox/settings.json`,
  journal logging, unit tests on a fake tree (refuses unknown names, out-of-range values, paths)
- polkit action `dev.tucanico.gearbox.helper` with `auth_admin_keep`; wire the window's controls and pins to it
- `gearbox-apply.service` at boot, after `tlp.service` and `thermald.service`
- `install.sh` / `uninstall.sh`, and a `.desktop` file so Gearbox shows in the app grid
- Languages: English only so far; decide whether to add translations
- Later: a tray menu for switching modes
