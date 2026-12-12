#!/bin/sh
# Installs Gearbox's root parts. Run it with: sudo sh install.sh
set -eu

if [ "$(id -u)" -ne 0 ]; then
    echo "Run it with sudo: sudo sh install.sh" >&2
    exit 1
fi
cd "$(dirname "$0")"

echo "Installing the helper to /usr/local/libexec/gearbox-helper"
install -d -o root -g root -m 0755 /usr/local/libexec
install -o root -g root -m 0755 helper/gearbox-helper /usr/local/libexec/gearbox-helper

echo "Installing the polkit rule (password, remembered for a few minutes)"
install -o root -g root -m 0644 data/dev.tucanico.gearbox.helper.policy \
    /usr/share/polkit-1/actions/dev.tucanico.gearbox.helper.policy

echo "Creating /etc/gearbox for the settings kept after reboot"
install -d -o root -g root -m 0755 /etc/gearbox

echo "Installing and enabling gearbox-apply.service (at boot: the kept settings, and on the charger the limits)"
install -o root -g root -m 0644 data/gearbox-apply.service /etc/systemd/system/gearbox-apply.service
systemctl daemon-reload
# reenable, not enable: it also removes the link an earlier install made under multi-user.target.
systemctl reenable gearbox-apply.service

echo "Installing the udev rule that puts the power limits back when the charger is plugged in"
install -o root -g root -m 0644 data/90-gearbox.rules /etc/udev/rules.d/90-gearbox.rules
udevadm control --reload

# thermald holds the CPU's power limit down (35 W after a reboot); Gearbox sets the limit instead.
echo "Turning thermald off for good (uninstall.sh turns it back on)"
systemctl disable --now thermald.service

echo "Done."
