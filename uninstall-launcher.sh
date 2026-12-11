#!/bin/sh
# Removes what install-launcher.sh added. Run it with: sh uninstall-launcher.sh
set -eu

data=${XDG_DATA_HOME:-$HOME/.local/share}
rm -f "$data/applications/dev.tucanico.gearbox.desktop" "$data/icons/hicolor/scalable/apps/dev.tucanico.gearbox.svg"
echo "Removed Gearbox from the app grid."
