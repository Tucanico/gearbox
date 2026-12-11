# Changelog

## 2026-12-11 10:21 — feat(ui): Gearbox window, read-only for now

First version of the window, from layout prototypes the user compared on screen: a sidebar (Performance, Battery,
Keyboard, Status, Advanced) with the five modes as large cards, the firmware's PL1/PL2 as sliders, and switches for
conservation mode, Fn lock, USB charging and thermald. The colours are a graphite palette with a red accent, in a
light and a dark version that follow the system setting, so the app doesn't look like GNOME Settings. Values are
re-read every 2 seconds because Fn+Q changes the mode with no event to listen to. Anything that needs root stays
disabled behind a banner until the helper exists; the keyboard backlight already works, through UPower, which needs
no root. The power limit shown as "in force" is the lowest of the enabled RAPL zones, because on this laptop the MMIO
zone held the CPU at 35 W while the MSR zone read 145 W with enabled=0.
