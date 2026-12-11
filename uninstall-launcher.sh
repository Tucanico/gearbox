#!/bin/sh
# Removes what install-launcher.sh added. Run it with: sh uninstall-launcher.sh
set -eu

data=${XDG_DATA_HOME:-$HOME/.local/share}
config=${XDG_CONFIG_HOME:-$HOME/.config}
rm -f "$data/applications/dev.tucanico.gearbox.desktop" "$data/icons/hicolor/scalable/apps/dev.tucanico.gearbox.svg" \
    "$config/autostart/dev.tucanico.gearbox.desktop"
echo "Removed Gearbox from the app grid and from login."
