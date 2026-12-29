# Changelog

## 2026-12-29 16:39 — fix(tray): keep Gearbox running when the tray goes away

The tray icon disappeared after the screen locked. GNOME turns its extensions off on the lock screen, including the
AppIndicator extension that shows the icon, and the tray took the tray going away to mean there was no tray at all:
it let go of the app, so Gearbox quit when no window was open and wasn't there after unlocking. Now it keeps running
and puts the icon back when the tray returns. Only when no tray appears within 30 s of starting does Gearbox end with
its window, as on a desktop without a tray; the wait also covers the extension coming up after Gearbox at login.

## 2026-12-23 09:20 — feat(tray): an Others group for the projects rarely opened

The projects window lists the projects the user rarely opens last, in their own group under Others, so the ones in
use stay together at the top; ticked ones there open after the rest. The list is `others` in
`~/.config/gearbox/projects.json` (paths from ~/Coding), out of the repository so project names stay private, and
saving the ticks keeps it. BackToLife can't be moved there: it stays first.

## 2026-12-23 09:07 — feat(tray): remember the ticked projects, open BackToLife in its workspace

The projects window now ticks again the projects that were opened last time (kept in
`~/.config/gearbox/projects.json`, beside the Wi-Fi list, out of the repository; Cancel keeps the old ticks). BackToLife
opens in its `Code/workspace` folder instead of the project folder, the folder the user works in.

## 2026-12-23 09:01 — feat(tray): open projects in VS Code from the tray

The tray menu has "Open projects in VS Code…", which opens a small window listing the project folders in ~/Coding,
~/Coding/Projects/Deployed and ~/Coding/Projects/Dev, each with a checkbox. Open runs `code .` in each ticked folder,
one after the other in the list's order. BackToLife is always first in the list, so it always opens first. When VS
Code isn't running yet, the first launch gets 5 s to start it before the next goes, to keep that order. The window is
its own small window, because the tray may have no Gearbox window to put a dialog on; it acts as a modal, closing on
Esc and when another window takes focus. Failures show as a desktop notification. "Open Gearbox" now looks for the
main window instead of the active one, which could be this window.

## 2026-12-12 15:49 — fix(boot): run the boot service, and put the limits back at boot on the charger

The first reboot showed `gearbox-apply.service` had never run: it was ordered after TLP and wanted by
multi-user.target, while TLP's own unit is ordered after multi-user.target, so systemd found an ordering cycle and
dropped it. It now belongs to graphical.target, and `install.sh` uses `systemctl reenable` so the old link under
multi-user.target goes. The same reboot showed the 35/30 W cap with thermald off, so the firmware sets it (at least
when booting on battery). The service now also runs `gearbox-helper limits` after the kept settings, which on the
charger puts the limits back (kept values, or 90 W); `limits` now does nothing on battery, where the firmware's
limits stay by the user's choice.

## 2026-12-11 13:00 — fix(helper): put the power limits back when the charger is plugged in

On battery, a mode switch makes the firmware set PL1 to 35 W, and it stayed there after plugging back in, so one mode
change on battery left the laptop slow until someone noticed. The user chose to leave the firmware's 35 W on battery,
which saves the battery, and to restore the limits on the charger. A udev rule, installed by `install.sh`, runs the
new `gearbox-helper limits` when the charger is plugged in: it writes PL1 and PL2 back to their kept values, or to
the standard 90 W, and logs what it changed. The helper keeps its own copy of the standard limits because it is
installed on its own; a test keeps it equal to the app's.

## 2026-12-11 12:58 — feat(launcher): start Gearbox in the tray at login

`install-launcher.sh` now also adds a login entry in `~/.config/autostart` that starts Gearbox with `--tray`, so the
mode is in the top bar from login without opening the window (the user's choice). `uninstall-launcher.sh` removes it
with the rest. The 35 W finding goes in docs/HARDWARE.md: a mode switch on battery sets PL1 to 35 W, and it stays
there after the charger goes back in.

## 2026-12-11 12:35 — feat(tray): tray menu for switching modes

Gearbox now sits in the top bar: the icon shows the current mode, and its menu switches between the modes, opens the
window or quits. Closing the window leaves Gearbox running there, and `--tray` starts it with no window (for starting
at login). The tray speaks the StatusNotifierItem D-Bus protocol that Ubuntu's AppIndicator extension shows, with the
menu over dbusmenu, so it needs no GTK 3 and no extra package (the usual AppIndicator library isn't installed). It
re-reads the mode every 2 s like the window, since Fn+Q sends no event. A failed change shows as a desktop
notification; the helper's error texts moved to system.py so the window and the tray share them.

## 2026-12-11 12:26 — docs: replace the build brief with hardware notes

BRIEF.md had done its job and had gone out of date: it named the MSR RAPL zone as the CPU's limit, when testing
showed it's the MMIO zone. What it knew about the laptop, corrected with the day's tests (which files control what,
the full-load results, how thermald and TLP behave, what was tried and left out), is now in docs/HARDWARE.md. Its
rules for building moved to CLAUDE.md, and its open checks to TODO.md. camera_power and fan_mode were tested: both
accept a write but read back 0 and change nothing, so they stay out of the window.

## 2026-12-11 12:06 — feat(launcher): app icon and app grid launcher

Gearbox had no launcher, so it could only be started from a terminal and showed GNOME's placeholder icon. It now has
its own icon (a gear with a red bolt on the graphite tile, picked from four drafts) and `install-launcher.sh`, which
puts the icon and a launcher in the user's own folders, no sudo. The launcher runs Gearbox from the repository folder,
so the script writes that folder's path into it; `uninstall-launcher.sh` removes both. The launcher's file is named
after the app's ID so GNOME matches the open window to it.

## 2026-12-11 11:32 — feat(ui): reset to standard on each page, thermald off restores the limits

Each page except Status has a "Reset to standard" button that puts back the setup the laptop usually runs with:
Performance mode with both power limits at 90 W, conservation mode on, Fn lock off, backlight off, USB charging on,
thermald off, and the first Wi-Fi connection in networks.json (so network names stay out of the code). Only the
settings that differ are sent, all in one helper call, so there is one password prompt at most; a toast offers Undo
instead of a confirmation dialog. Kept settings stay kept and take the standard value. Turning thermald off now also
puts the power limits back (to their kept values, or to standard), because thermald lowers PL1 while it runs and
leaves it there when stopped (75 W after the test on 11 Dec). For this the helper's `set` takes several settings and
checks them all before writing any, and the window reads the kept values, not only their names.

## 2026-12-11 10:45 — feat(helper): root helper, boot service and install scripts

Settings can now be changed and kept after reboot. `gearbox-helper` is the only part that runs as root (through
pkexec, with a password remembered for a few minutes, or at boot from `gearbox-apply.service`). It changes a fixed
list of settings, checks every value against its choices or range, never takes a path from its arguments, and logs
each change to the journal; the kept values live in `/etc/gearbox/settings.json`. The tests on 11 Dec decided what the
power-limit sliders control: the firmware's own PL1/PL2 can't be written outside Custom mode, and Custom can't be
reached (writing it is refused, Fn+Q skips it), so the sliders set the MMIO RAPL limits, the ones thermald held at
35 W, within the firmware's ranges (50 to 135 W, 60 to 210 W). The Custom card is gone for the same reason.
`install.sh` turns thermald off for good (the user's choice) and `uninstall.sh` turns it back on and removes every
file. The window calls the helper for every change and shows the real value again afterwards, whether it worked or
not, and holds its 2-second refresh while a password prompt is open.

## 2026-12-11 10:33 — feat(network): Wi-Fi page replacing the five desktop launchers

The user switched between access points with five desktop launchers, each running `nmcli connection up` on a saved
connection. Gearbox now has a Network page that lists them, ticks the one that is up (re-read every 2 seconds) and
switches on a click, reporting success or failure in a message once the connection has finished coming up, as the
launchers did with a notification. It needs no root: NetworkManager lets the logged-in user bring up saved
connections. The list lives in `~/.config/gearbox/networks.json`, outside the repository, so network names stay out of
it. Three of the five connections the launchers name don't exist in NetworkManager; the page shows them greyed out.

## 2026-12-11 10:26 — fix(ui): full colour controls instead of greyed out

The window looked unlike the "Graphite red" prototype the user chose, because every control that needs root was
disabled (GTK draws those faded, so the red mode card turned pale pink) and a grey banner sat on top. Now all
controls stay in full colour and clickable, and the banner is gone. Until the helper exists, a click shows a short
message and the control goes back to the real value. The same message-and-revert will be needed once the helper is
there, for a cancelled password or a failed write.

## 2026-12-11 10:21 — feat(ui): Gearbox window, read-only for now

First version of the window, from layout prototypes the user compared on screen: a sidebar (Performance, Battery,
Keyboard, Status, Advanced) with the five modes as large cards, the firmware's PL1/PL2 as sliders, and switches for
conservation mode, Fn lock, USB charging and thermald. The colours are a graphite palette with a red accent, in a
light and a dark version that follow the system setting, so the app doesn't look like GNOME Settings. Values are
re-read every 2 seconds because Fn+Q changes the mode with no event to listen to. Anything that needs root stays
disabled behind a banner until the helper exists; the keyboard backlight already works, through UPower, which needs
no root. The power limit shown as "in force" is the lowest of the enabled RAPL zones, because on this laptop the MMIO
zone held the CPU at 35 W while the MSR zone read 145 W with enabled=0.
