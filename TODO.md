# TODO

- Test the pins (every other control works, and both power limits hold under full load, 11 Dec)
- After a reboot: the kept settings are back with no 35 W cap (RAPL limits and MHz under load)
- After suspend and resume: do the MMIO limits survive? If not, re-apply then too (a resume hook). Plugging and
  unplugging the charger leaves them alone (11 Dec)
- Charger rule: it runs on plug-in (13:15, "limits already in place"); still to see it put back a 35 W PL1 (on
  battery switch to Performance, then plug in)
- With conservation mode on, the battery stops charging near 80%
- A Fn+Q change shows in the window within a few seconds
- After `sudo sh uninstall.sh`, none of its files are left behind
- Tray: test switching modes from its menu, and that it shows after logging in (the rest is tested, 11 Dec)
