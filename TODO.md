# TODO

- Test the pins, and that under full load the CPU's power follows PL1 (every other control works, 11 Dec; PL2
  holds at 90 W under full load)
- Test the reset buttons and the thermald switch restoring the limits (needs `sudo sh install.sh` again)
- After a reboot: the kept settings are back with no 35 W cap (RAPL limits and MHz under load)
- After suspend and resume, and after plugging or unplugging the charger: do the MMIO limits survive? If not,
  re-apply then too (a resume hook, a udev rule on `power_supply`)
- The 35 W PL1 after the first fix run on battery (11 Dec) is unexplained: a mode switch on AC didn't reset it
- Test camera_power and fan_mode; add them to the window only if they do something
- A `.desktop` file so Gearbox shows in the app grid
- BRIEF.md names the wrong RAPL interface (intel-rapl:0 instead of intel-rapl-mmio:0); correct it if the user agrees
- Languages: English only so far; decide whether to add translations
- Later: a tray menu for switching modes
