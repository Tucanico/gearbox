# TODO

- Tests A (does a mode switch reset the MMIO PL1?) and B (does thermald write the 35/30 W?), handed to the user
- Test C: firmware PL1/PL2 in each mode, and which modes accept writes
- Decide with the user how to treat thermald, from tests A and B
- Test camera_power and fan_mode; add them to the window only if they do something
- Root helper (`gearbox-helper`): fixed settings table, `set`, `save`, `apply`, `/etc/gearbox/settings.json`,
  journal logging, unit tests on a fake tree (refuses unknown names, out-of-range values, paths)
- polkit action `dev.tucanico.gearbox.helper` with `auth_admin_keep`; wire the window's controls and pins to it
- `gearbox-apply.service` at boot, after `tlp.service` and `thermald.service`
- `install.sh` / `uninstall.sh`, and a `.desktop` file so Gearbox shows in the app grid
- Languages: English only so far; decide whether to add translations
- Later: a tray menu for switching modes
