# TODO

- Test the pins (every other control works, and both power limits hold under full load, 11 Dec)
- After `sudo sh install.sh`, reboot on the charger with mode, PL1 and PL2 pinned: gearbox-apply.service runs (no
  ordering cycle in `journalctl -b -u gearbox-apply`), the kept settings are back, limits 90/90 W
- After suspend and resume: do the MMIO limits survive? If not, re-apply then too (a resume hook). Plugging and
  unplugging the charger leaves them alone (11 Dec)
- With conservation mode on, the battery stops charging near 80%
- A Fn+Q change shows in the window within a few seconds
- After `sudo sh uninstall.sh`, none of its files are left behind
- Tray: test switching modes from its menu, and that the icon is back after locking and unlocking the screen
- Projects window: open a few in VS Code (BackToLife first, in Code/workspace), the ticks come back next time, Esc
  closes it; also with VS Code not running yet
