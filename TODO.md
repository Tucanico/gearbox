# TODO

- Install (`sudo sh install.sh`) and test each control on the laptop: mode (and the power button's light), PL1/PL2
  (under load the CPU's power follows them), conservation mode, Fn lock, USB charging, backlight, thermald, pins
- After a reboot: the kept settings are back with no 35 W cap (RAPL limits and MHz under load)
- After suspend and resume, and after plugging or unplugging the charger: do the MMIO limits survive? If not,
  re-apply then too (a resume hook, a udev rule on `power_supply`)
- The 35 W PL1 after the first fix run on battery (11 Dec) is unexplained: a mode switch on AC didn't reset it
- Wi-Fi: three of the five connections in networks.json don't exist in NetworkManager; create them if the user wants
- Test camera_power and fan_mode; add them to the window only if they do something
- A `.desktop` file so Gearbox shows in the app grid
- BRIEF.md names the wrong RAPL interface (intel-rapl:0 instead of intel-rapl-mmio:0); correct it if the user agrees
- Languages: English only so far; decide whether to add translations
- Later: a tray menu for switching modes
