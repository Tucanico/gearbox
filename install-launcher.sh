#!/bin/sh
# Adds Gearbox to the app grid for you (its icon, and a launcher that runs it from this folder) and starts it in the
# tray when you log in. No sudo.
# Run it with: sh install-launcher.sh (again after moving the folder)
set -eu

if [ "$(id -u)" -eq 0 ]; then
    echo "Run it as yourself, without sudo: sh install-launcher.sh" >&2
    exit 1
fi
repo=$(cd "$(dirname "$0")" && pwd)
data=${XDG_DATA_HOME:-$HOME/.local/share}
config=${XDG_CONFIG_HOME:-$HOME/.config}

echo "Installing the icon to $data/icons/hicolor/scalable/apps"
install -D -m 0644 "$repo/data/icons/dev.tucanico.gearbox.svg" \
    "$data/icons/hicolor/scalable/apps/dev.tucanico.gearbox.svg"

# The file name has to be the app's ID: that is how GNOME matches the open window to this launcher and its icon.
echo "Installing the launcher to $data/applications, running Gearbox from $repo"
install -d "$data/applications"
sed "s|@REPO@|$repo|" "$repo/data/dev.tucanico.gearbox.desktop.in" > "$data/applications/dev.tucanico.gearbox.desktop"

echo "Starting Gearbox in the tray at login ($config/autostart)"
install -d "$config/autostart"
sed -e "s|@REPO@|$repo|" -e "s|^Exec=python3 -m gearbox$|Exec=python3 -m gearbox --tray|" \
    "$repo/data/dev.tucanico.gearbox.desktop.in" > "$config/autostart/dev.tucanico.gearbox.desktop"

echo "Done: Gearbox is in the app grid, and in the tray from your next login."
