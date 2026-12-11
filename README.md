# Gearbox

A GNOME app for the Lenovo Legion Pro 5's hardware settings: power mode, CPU power limits, battery conservation,
Fn lock, keyboard backlight and USB charging, with a status page for temperature, fans, clock and the power limit in
force.

## Requirements

Ubuntu 26.04 with GNOME: `python3-gi`, GTK 4 and libadwaita 1.9 (all installed by default).

## Run

From the repository root:

    python3 -m gearbox

Until the root helper is installed (`/usr/local/libexec/gearbox-helper`, not built yet) the window shows the values
but can only change the keyboard backlight.

## Wi-Fi list

The Network page lists the connections in `~/.config/gearbox/networks.json` (kept out of the repository so network
names stay private). `label` is what the page shows, `connection` is the NetworkManager connection's name:

    {"wifi": [{"label": "Router 5G", "connection": "Home-5G"}]}

## Tests

    python3 -m unittest discover -s tests
