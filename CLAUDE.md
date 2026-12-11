# Gearbox

Coding rules: ~/.claude/coding-rules.md. Hardware notes: docs/HARDWARE.md.

## Rules for this project

- Anything that needs root (writing to sysfs, systemctl, installing into /usr or /etc, editing TLP's config) is done
  by the user: write the commands or the script, say what each does, and let the user run it.
- Reading outside the repository is fine without asking for: /sys, /proc, /etc/tlp*, /etc/thermald, the status and
  journal of thermald and TLP, the journal of gearbox-helper, ~/.config/gearbox, and the ~/Desktop Wi-Fi launchers.
- Use only the kernel's own interfaces (docs/HARDWARE.md). No kernel modules (no LenovoLegionLinux driver), no EC or
  MSR writes, no fan curves.
- Test each control on this laptop before showing it in the app; leave out the ones that do nothing, and say which.
- The power limits never go outside the firmware's own min and max.
- Network names stay out of the repository: the Wi-Fi list lives in ~/.config/gearbox/networks.json.

@SESSION.md
