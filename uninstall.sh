#!/bin/sh
# Removes everything install.sh put in place and turns thermald back on. Run it with: sudo sh uninstall.sh
set -eu

if [ "$(id -u)" -ne 0 ]; then
    echo "Run it with sudo: sudo sh uninstall.sh" >&2
    exit 1
fi

echo "Disabling and removing gearbox-apply.service"
systemctl disable gearbox-apply.service 2>/dev/null || true
rm -f /etc/systemd/system/gearbox-apply.service
systemctl daemon-reload

echo "Removing the udev rule"
rm -f /etc/udev/rules.d/90-gearbox.rules
udevadm control --reload

echo "Removing the helper, the polkit rule and the kept settings"
rm -f /usr/local/libexec/gearbox-helper
rm -f /usr/share/polkit-1/actions/dev.tucanico.gearbox.helper.policy
rm -rf /etc/gearbox

echo "Turning thermald back on"
systemctl enable --now thermald.service

echo "Done."
