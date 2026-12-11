"""The standard setup: what this laptop usually runs with, and what each page's reset button puts back.
The Wi-Fi one is the first entry of networks.json, so network names stay out of the code."""

STANDARD = {
    "mode": "performance",
    "pl1": "90",
    "pl2": "90",
    "conservation_mode": "1",
    "fn_lock": "0",
    "kbd_backlight": "0",
    "usb_charging": "1",
    "thermald": "off",
}

LIMITS = ("pl1", "pl2")


def current(snap, thermald):
    """Each setting's value as the helper takes it, for those this laptop has right now."""
    values = {"mode": snap.profile, "kbd_backlight": None if snap.backlight is None else str(snap.backlight),
              "thermald": None if thermald is None else ("on" if thermald else "off")}
    values.update({name: str(limit.value) for name, limit in snap.limits.items()})
    values.update({name: "1" if on else "0" for name, on in snap.switches.items()})
    return {name: value for name, value in values.items() if value is not None}


def limits_back(values, kept):
    """The power limits to write when thermald stops: it lowers PL1 while it runs and leaves it there when stopped
    (75 W after a test on 11 Dec 2026). A kept limit goes back to its kept value, the others to standard."""
    return [(name, kept.get(name, STANDARD[name])) for name in LIMITS if name in values]


def reset(settings, values, kept):
    """The (setting, value) changes that put these settings back to standard; empty if they already are."""
    changes = [(name, STANDARD[name]) for name in settings if name in values and values[name] != STANDARD[name]]
    if ("thermald", "off") in changes:
        changes += limits_back(values, kept)
    return changes


def undo(changes, values):
    """The changes that put back what was there before, newest first."""
    return [(name, values[name]) for name, _value in reversed(changes)]
