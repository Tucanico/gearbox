# Gearbox

A GNOME app for the Lenovo Legion Pro 5's hardware settings: power mode, CPU power limits, battery conservation,
Fn lock, keyboard backlight and USB charging, with a status page for temperature, fans, clock and the power limit in
force.

## Requirements

Ubuntu 26.04 with GNOME: `python3-gi`, GTK 4 and libadwaita 1.9 (all installed by default).

## Run

From the repository root:

    python3 -m gearbox          # the window, and Gearbox in the tray
    python3 -m gearbox --tray   # only in the tray

Closing the window leaves Gearbox in the tray; Quit in the tray menu ends it. The tray needs GNOME's AppIndicator
extension (on by default in Ubuntu); without it, closing the window ends Gearbox.

Without the root parts installed the window shows the values but can only change the keyboard backlight and Wi-Fi.

To have it in the app grid, with its icon, and in the tray from login (no sudo; run it again after moving the
folder):

    sh install-launcher.sh
    sh uninstall-launcher.sh

## Install the root parts

    sudo sh install.sh

Installs the helper (`/usr/local/libexec/gearbox-helper`), the polkit rule (Gearbox asks for your password and
remembers it for a few minutes), `/etc/gearbox` for the settings kept after reboot, `gearbox-apply.service`, which
applies them at boot and, on the charger, puts the power limits back, and a udev rule
(`/etc/udev/rules.d/90-gearbox.rules`) that puts them back when the charger is plugged in. It also turns thermald off for good, because thermald holds the CPU's power limit down.

    sudo sh uninstall.sh

Removes all of it and turns thermald back on.

The helper can be run by hand; its changes are logged under `journalctl -t gearbox-helper`:

    pkexec /usr/local/libexec/gearbox-helper set pl1 90      # mode, pl1, pl2, conservation_mode, fn_lock,
    pkexec /usr/local/libexec/gearbox-helper set pl1 90 pl2 90   # usb_charging, kbd_backlight, thermald
    pkexec /usr/local/libexec/gearbox-helper keep pl1
    pkexec /usr/local/libexec/gearbox-helper forget pl1
    pkexec /usr/local/libexec/gearbox-helper limits          # PL1/PL2 back to kept values, or to 90 W
    sudo /usr/local/libexec/gearbox-helper apply

## Wi-Fi list

The Network page lists the connections in `~/.config/gearbox/networks.json` (kept out of the repository so network
names stay private). `label` is what the page shows, `connection` is the NetworkManager connection's name. The first
entry is the standard one, which the page's reset button connects to:

    {"wifi": [{"label": "Router 5G", "connection": "Home-5G"}]}

## Projects list

The tray's "Open projects in VS Code…" lists the folders in `~/Coding`, `~/Coding/Projects/Deployed` and
`~/Coding/Projects/Dev`. `~/.config/gearbox/projects.json` keeps the ticks from the last Open, and `others` lists the
projects to show last, under Others, as paths from `~/Coding`:

    {"others": ["Projects/Deployed/Some Project"]}

## Tests

    python3 -m unittest discover -s tests
