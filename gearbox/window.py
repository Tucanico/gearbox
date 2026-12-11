"""Gearbox's main window: a sidebar of sections whose values are re-read every few seconds."""
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from . import hw, netconfig, standard, system  # noqa: E402
from .i18n import _  # noqa: E402

# Fn+Q changes the mode from the firmware side with no event to listen to, so the window polls.
REFRESH_SECONDS = 2
# A slider sends its value this long after the last move, so a drag asks the helper once, not for every watt.
SLIDER_SETTLE_MS = 700

MODES = {
    "low-power": (_("Quiet"), "power-profile-power-saver-symbolic"),
    "balanced": (_("Balanced"), "power-profile-balanced-symbolic"),
    "performance": (_("Performance"), "power-profile-performance-symbolic"),
    "max-power": (_("Extreme"), "speedometer-symbolic"),
    "custom": (_("Custom"), "emblem-system-symbolic"),
}

BATTERY_STATUS = {
    "Charging": _("Charging"),
    "Discharging": _("Discharging"),
    "Full": _("Full"),
    "Not charging": _("Not charging"),
}

UNKNOWN = _("Unknown")
NO_HELPER = _("Gearbox's helper isn't installed yet, so this can't be changed.")


class GearboxWindow(Adw.ApplicationWindow):
    def __init__(self, app, reader=None):
        super().__init__(application=app, title=_("Gearbox"))
        self.set_default_size(900, 640)
        self.set_size_request(360, 400)
        self.reader = reader or hw.Reader()
        self._updating = False
        self._busy = 0
        self._toast = None
        self._kept = {}
        self._slider_timers = {}
        self.mode_buttons = {}
        self.limit_widgets = {}
        self._limit_specs = {}
        self.switches = {}
        self.pins = {}
        self.values = {}
        self.backlight_toggles = None
        self.wifi_rows = {}
        self.networks = []
        try:
            self.backlight = system.Backlight()
        except GLib.Error:
            self.backlight = None
        try:
            self.wifi = system.Wifi()
        except GLib.Error:
            self.wifi = None

        snap = self.reader.read()
        self.toasts = Adw.ToastOverlay(child=self._build(snap))
        self.set_content(self.toasts)
        self.refresh(snap)
        self._timer = GLib.timeout_add_seconds(REFRESH_SECONDS, self._tick)
        self.connect("close-request", self._on_close)

    # --- layout ---

    def _build(self, snap):
        values = standard.current(snap, system.unit_active("thermald.service"))
        # Each page's reset group comes after its other groups: the Wi-Fi one needs the list _group_wifi reads.
        sections = [
            (_("Performance"), "power-profile-performance-symbolic",
             [self._group_mode(snap), self._group_limits(snap), self._group_reset(values, ("mode", "pl1", "pl2"))]),
            (_("Battery"), "battery-symbolic",
             [self._group_battery(snap), self._group_reset(values, ("conservation_mode",))]),
            (_("Keyboard"), "input-keyboard-symbolic",
             [self._group_keyboard(snap), self._group_other(snap),
              self._group_reset(values, ("fn_lock", "kbd_backlight", "usb_charging"))]),
            (_("Network"), "network-wireless-symbolic", [self._group_wifi(), self._group_wifi_reset()]),
            (_("Status"), "utilities-system-monitor-symbolic", [self._group_status()]),
            (_("Advanced"), "applications-engineering-symbolic",
             [self._group_advanced(), self._group_reset(values, ("thermald",))]),
        ]
        stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.sidebar = Gtk.ListBox()
        self.sidebar.add_css_class("navigation-sidebar")
        for title, icon, groups in sections:
            stack.add_named(self._page(groups), title)
            entry = Gtk.Box(spacing=12, margin_top=6, margin_bottom=6)
            entry.append(Gtk.Image(icon_name=icon))
            entry.append(Gtk.Label(label=title, xalign=0))
            self.sidebar.append(entry)

        split = Adw.NavigationSplitView(max_sidebar_width=220)
        content = Adw.NavigationPage(title=sections[0][0])

        def on_selected(_listbox, row):
            if row is not None:
                title = sections[row.get_index()][0]
                stack.set_visible_child_name(title)
                content.set_title(title)

        self.sidebar.connect("row-selected", on_selected)
        self.sidebar.connect("row-activated", lambda *_args: split.set_show_content(True))
        self.sidebar.select_row(self.sidebar.get_row_at_index(0))

        side = Adw.ToolbarView()
        side.add_top_bar(Adw.HeaderBar(title_widget=Adw.WindowTitle(title=_("Gearbox"))))
        side.set_content(Gtk.ScrolledWindow(child=self.sidebar, hscrollbar_policy=Gtk.PolicyType.NEVER))

        header = Adw.HeaderBar(show_title=False)
        body = Adw.ToolbarView()
        body.add_top_bar(header)
        body.set_content(stack)
        content.set_child(body)
        split.set_sidebar(Adw.NavigationPage(title=_("Gearbox"), child=side))
        split.set_content(content)

        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 500sp"))
        narrow.add_setter(split, "collapsed", True)
        narrow.add_setter(header, "show-title", True)
        self.add_breakpoint(narrow)
        return split

    def _pin(self, setting):
        button = Gtk.ToggleButton(icon_name="view-pin-symbolic", valign=Gtk.Align.CENTER,
                                  tooltip_text=_("Keep after reboot"))
        button.add_css_class("flat")
        button.connect("toggled", self._on_pin, setting)
        self.pins[setting] = button
        return button

    @staticmethod
    def _page(groups):
        # Not Adw.PreferencesPage: its fixed width (about 550 px here) is too narrow for five mode cards in a row.
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24,
                      margin_top=24, margin_bottom=24, margin_start=12, margin_end=12)
        for group in groups:
            if group is not None:
                box.append(group)
        clamp = Adw.Clamp(maximum_size=640, tightening_threshold=480, child=box)
        return Gtk.ScrolledWindow(child=clamp, hscrollbar_policy=Gtk.PolicyType.NEVER)

    def _group_mode(self, snap):
        group = Adw.PreferencesGroup(title=_("Mode"), description=_("Fn+Q switches it too."))
        if not snap.profiles:
            group.add(Adw.ActionRow(title=_("Not available on this laptop")))
            return group
        group.set_header_suffix(self._pin("mode"))
        # Custom is offered by the driver, but the firmware refuses it and Fn+Q never reaches it on this laptop.
        modes = [profile for profile in snap.profiles if profile != "custom"]
        cards = Gtk.FlowBox(homogeneous=True, min_children_per_line=2, max_children_per_line=len(modes),
                            selection_mode=Gtk.SelectionMode.NONE, column_spacing=8, row_spacing=8)
        first = None
        for name in modes:
            label, icon = MODES.get(name, (name, "emblem-system-symbolic"))
            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            inner.append(Gtk.Image(icon_name=icon, pixel_size=28))
            inner.append(Gtk.Label(label=label))
            button = Gtk.ToggleButton(child=inner)
            button.add_css_class("card")
            button.add_css_class("mode-card")
            if first is None:
                first = button
            else:
                button.set_group(first)
            button.connect("toggled", self._on_mode, name)
            cards.append(Gtk.FlowBoxChild(child=button, focusable=False))
            self.mode_buttons[name] = button
        group.add(cards)
        return group

    def _group_limits(self, snap):
        group = Adw.PreferencesGroup(title=_("Power limits"),
                                     description=_("The CPU's power limits, within the range the firmware allows."))
        for key, title in (("pl1", _("Sustained (PL1)")), ("pl2", _("Boost (PL2)"))):
            if key in snap.limits:
                group.add(self._limit_row(key, title))
        if not self.limit_widgets:
            group.add(Adw.ActionRow(title=_("Not available on this laptop")))
        return group

    def _limit_row(self, key, title):
        row = Adw.PreferencesRow(activatable=False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                      margin_top=10, margin_bottom=8, margin_start=12, margin_end=12)
        head = Gtk.Box(spacing=12)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        texts.append(Gtk.Label(label=title, xalign=0))
        range_label = Gtk.Label(xalign=0)
        range_label.add_css_class("dim-label")
        range_label.add_css_class("caption")
        texts.append(range_label)
        value = Gtk.Label(valign=Gtk.Align.CENTER)
        value.add_css_class("numeric")
        value.add_css_class("heading")
        head.append(texts)
        head.append(value)
        head.append(self._pin(key))
        scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, draw_value=False)
        scale.connect("change-value", self._on_slide, key)
        box.append(head)
        box.append(scale)
        row.set_child(box)
        self.limit_widgets[key] = (scale, value, range_label)
        return row

    def _switch_row(self, key, title, subtitle, keepable=True):
        row = Adw.ActionRow(title=title, subtitle=subtitle)
        switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        switch.connect("notify::active", self._on_switch, key)
        if keepable:
            row.add_suffix(self._pin(key))
        row.add_suffix(switch)
        row.set_activatable_widget(switch)
        self.switches[key] = switch
        return row

    def _value_row(self, key, title, subtitle=None):
        row = Adw.ActionRow(title=title, subtitle=subtitle or "")
        label = Gtk.Label()
        label.add_css_class("numeric")
        label.add_css_class("dim-label")
        row.add_suffix(label)
        self.values[key] = (row, label)
        return row

    def _group_battery(self, snap):
        group = Adw.PreferencesGroup(title=_("Battery"))
        if "conservation_mode" in snap.switches:
            group.add(self._switch_row("conservation_mode", _("Conservation mode"),
                                       _("Stops charging at about 80%")))
        group.add(self._value_row("battery", _("Charge")))
        group.add(self._value_row("charger", _("Charger")))
        return group

    def _group_keyboard(self, snap):
        group = Adw.PreferencesGroup(title=_("Keyboard"))
        if "fn_lock" in snap.switches:
            group.add(self._switch_row("fn_lock", _("Fn lock"), _("F1 to F12 act without holding Fn")))
        if snap.backlight_max:
            group.add(self._backlight_row(snap.backlight_max))
        return group

    def _backlight_row(self, maximum):
        row = Adw.ActionRow(title=_("Backlight"))
        toggles = Adw.ToggleGroup(valign=Gtk.Align.CENTER, sensitive=self.backlight is not None)
        names = [_("Off"), _("Low"), _("High")] if maximum == 2 else [str(i) for i in range(maximum + 1)]
        for level, label in enumerate(names):
            toggles.add(Adw.Toggle(name=str(level), label=label))
        toggles.connect("notify::active-name", self._on_backlight)
        row.add_suffix(self._pin("kbd_backlight"))
        row.add_suffix(toggles)
        self.backlight_toggles = toggles
        return row

    def _group_other(self, snap):
        if "usb_charging" not in snap.switches:
            return None
        group = Adw.PreferencesGroup(title=_("Other"))
        group.add(self._switch_row("usb_charging", _("USB charging while off"),
                                   _("Lets a USB port charge devices while the laptop is off")))
        return group

    def _group_wifi(self):
        path = str(netconfig.CONFIG).replace(str(Path.home()), "~", 1)
        group = Adw.PreferencesGroup(title=_("Wi-Fi"), description=_("The list comes from {path}.").format(path=path))
        if self.wifi is None:
            group.add(Adw.ActionRow(title=_("NetworkManager isn't available")))
            return group
        try:
            networks = netconfig.load()
        except netconfig.ConfigError as error:
            group.add(Adw.ActionRow(title=_("Couldn't read the list"), subtitle=str(error)))
            return group
        if not networks:
            group.add(Adw.ActionRow(title=_("No connections set up"),
                                    subtitle=_("Add them to {path}.").format(path=path)))
            return group
        self.networks = networks
        for network in networks:
            row = Adw.ActionRow(title=network.label, activatable=True)
            row.add_prefix(Gtk.Image(icon_name="network-wireless-symbolic"))
            spinner = Adw.Spinner(visible=False)
            tick = Gtk.Image(icon_name="object-select-symbolic", visible=False, tooltip_text=_("Connected"))
            tick.add_css_class("accent")
            row.add_suffix(spinner)
            row.add_suffix(tick)
            row.connect("activated", self._on_wifi, network)
            group.add(row)
            self.wifi_rows[network.connection] = (row, tick, spinner)
        return group

    def _reset_group(self, handler, *args):
        group = Adw.PreferencesGroup()
        row = Adw.ButtonRow(title=_("Reset to standard"), start_icon_name="edit-undo-symbolic")
        row.connect("activated", handler, *args)
        group.add(row)
        return group

    def _group_reset(self, values, settings):
        if not any(name in values for name in settings):
            return None
        return self._reset_group(self._on_reset, settings)

    def _group_wifi_reset(self):
        return self._reset_group(self._on_reset_wifi) if self.networks else None

    def _group_status(self):
        group = Adw.PreferencesGroup(title=_("Status"))
        group.add(self._value_row("temp", _("CPU temperature")))
        group.add(self._value_row("fans", _("Fans")))
        group.add(self._value_row("clock", _("CPU clock"), _("Average of all cores")))
        group.add(self._value_row("rapl", _("Power limit in force"), _("Sustained / short-term")))
        return group

    def _group_advanced(self):
        if system.unit_active("thermald.service") is None:
            return None
        group = Adw.PreferencesGroup(title=_("Advanced"))
        # No pin: turning thermald on or off already lasts across reboots.
        group.add(self._switch_row("thermald", _("Thermal daemon (thermald)"),
                                   _("Intel's thermal daemon. While on, it holds the CPU's power limit down."),
                                   keepable=False))
        return group

    # --- values ---

    def refresh(self, snap):
        self._updating = True
        try:
            if snap.profile in self.mode_buttons:
                self.mode_buttons[snap.profile].set_active(True)
            for key, (scale, value, range_label) in self.limit_widgets.items():
                limit = snap.limits.get(key)
                if limit is not None and key not in self._slider_timers:
                    self._show_limit(key, limit, scale, value, range_label)
            for key, switch in self.switches.items():
                state = system.unit_active("thermald.service") if key == "thermald" else snap.switches.get(key)
                if state is not None:
                    switch.set_active(state)
            if self.backlight_toggles is not None and snap.backlight is not None:
                self.backlight_toggles.set_active_name(str(snap.backlight))
            self._kept = snap.kept
            for setting, pin in self.pins.items():
                pin.set_active(setting in snap.kept)
            self._show_values(snap)
            self._show_wifi()
        finally:
            self._updating = False

    def _show_limit(self, key, limit, scale, value, range_label):
        spec = (limit.min, limit.max, limit.step)
        if self._limit_specs.get(key) != spec:
            self._limit_specs[key] = spec
            scale.set_range(limit.min, limit.max)
            scale.set_increments(limit.step, limit.step * 5)
            range_label.set_label(_("{min}–{max} W").format(min=limit.min, max=limit.max))
        # A limit below the range (thermald's 35 W) still shows its real number; the slider stops at the minimum.
        scale.set_value(limit.value)
        value.set_label(_("{watts} W").format(watts=limit.value))

    def _show_values(self, snap):
        def show(key, text, subtitle=None):
            row, label = self.values[key]
            label.set_label(text)
            if subtitle is not None:
                row.set_subtitle(subtitle)

        show("battery", UNKNOWN if snap.battery is None else _("{percent}%").format(percent=snap.battery),
             BATTERY_STATUS.get(snap.battery_status, snap.battery_status or ""))
        show("charger", UNKNOWN if snap.charger is None else (_("Plugged in") if snap.charger else _("Unplugged")))
        show("temp", UNKNOWN if snap.cpu_temp is None else _("{degrees:.0f} °C").format(degrees=snap.cpu_temp))
        show("fans", _("{speeds} rpm").format(speeds=" / ".join(map(str, snap.fans))) if snap.fans else UNKNOWN)
        show("clock", UNKNOWN if snap.cpu_mhz is None else _("{ghz:.1f} GHz").format(ghz=snap.cpu_mhz / 1000))
        if snap.rapl_long is None:
            show("rapl", UNKNOWN)
        elif snap.rapl_short is None:
            show("rapl", _("{watts:.0f} W").format(watts=snap.rapl_long))
        else:
            show("rapl", _("{long:.0f} / {short:.0f} W").format(long=snap.rapl_long, short=snap.rapl_short))

    def _show_wifi(self):
        if not self.wifi_rows:
            return
        active = self.wifi.active()
        for name, (row, tick, _spinner) in self.wifi_rows.items():
            saved = self.wifi.saved(name)
            row.set_sensitive(saved)
            row.set_subtitle(name if saved else _("{name}: not saved in NetworkManager").format(name=name))
            tick.set_visible(name in active)

    # --- events ---

    def _on_wifi(self, _row, network, undo=None):
        if network.connection in self.wifi.active():
            return
        spinner = self.wifi_rows[network.connection][2]
        spinner.set_visible(True)

        def done(error):
            spinner.set_visible(False)
            if error is None:
                self._notify(_("Connected to {label}").format(label=network.label), undo)
            else:
                self._notify(_("Couldn't connect to {label}: {error}").format(label=network.label, error=error))
            self._show_wifi()

        self.wifi.bring_up(network.connection, done)

    def _on_backlight(self, toggles, _pspec):
        if self._updating:
            return
        self._send([("kbd_backlight", toggles.get_active_name())])

    def _show_error(self, message):
        self._notify(_("Couldn't change the backlight: {error}").format(error=message))

    def _on_mode(self, button, mode):
        # Toggling one card also untoggles the old one: react only to the card being chosen.
        if not self._updating and button.get_active():
            self._change(["set", "mode", mode])

    def _on_switch(self, switch, _pspec, setting):
        if self._updating:
            return
        if setting == "thermald" and switch.get_active():
            self._change(["set", "thermald", "on"])
        elif setting == "thermald":
            snap, values = self._fresh()
            self._send([("thermald", "off"), *standard.limits_back(values, snap.kept)])
        else:
            self._change(["set", setting, "1" if switch.get_active() else "0"])

    def _on_pin(self, button, setting):
        if not self._updating:
            self._change(["keep" if button.get_active() else "forget", setting])

    def _on_slide(self, scale, _scroll, value, setting):
        if not system.helper_installed():
            self._notify(NO_HELPER)
            return True  # keeps the slider where it is, so a drag needs no undoing
        adjustment = scale.get_adjustment()
        watts = round(min(max(value, adjustment.get_lower()), adjustment.get_upper()))
        self.limit_widgets[setting][1].set_label(_("{watts} W").format(watts=watts))
        if setting in self._slider_timers:
            GLib.source_remove(self._slider_timers[setting])
        else:
            self._busy += 1
        self._slider_timers[setting] = GLib.timeout_add(SLIDER_SETTLE_MS, self._send_limit, setting)
        return False

    def _send_limit(self, setting):
        del self._slider_timers[setting]
        self._busy -= 1
        watts = round(self.limit_widgets[setting][0].get_value())
        self._change(["set", setting, str(watts)])
        return GLib.SOURCE_REMOVE

    def _on_reset(self, _row, settings):
        snap, values = self._fresh()
        changes = standard.reset(settings, values, snap.kept)
        if not changes:
            self._notify(_("Already on the standard setup."))
            return
        undo = standard.undo(changes, values)
        self._send(changes, lambda: self._notify(_("Back to the standard setup."), lambda: self._send(undo)))

    def _on_reset_wifi(self, _row):
        first, active = self.networks[0], self.wifi.active()
        if first.connection in active:
            self._notify(_("Already on the standard setup."))
            return
        previous = next((network for network in self.networks if network.connection in active), None)
        self._on_wifi(None, first, previous and (lambda: self._on_wifi(None, previous)))

    def _fresh(self):
        snap = self.reader.read()
        return snap, standard.current(snap, system.unit_active("thermald.service"))

    def _send(self, changes, on_success=None):
        """Makes the (setting, value) changes with one password prompt at most. The backlight goes through UPower,
        which needs none, unless it is kept: then through the helper, so the kept level follows the change."""
        rest = []
        for name, value in changes:
            if name == "kbd_backlight" and name not in self._kept and self.backlight is not None:
                self.backlight.set(int(value), self._show_error)
            else:
                rest.append((name, value))
        if rest:
            self._change(["set", *(item for change in rest for item in change)], on_success)
        elif on_success is not None:
            on_success()

    def _change(self, args, on_success=None):
        """Asks the root helper for a change, then shows the real values again, whether it worked or not."""
        if not system.helper_installed():
            self._refuse()
            return
        # While the password prompt is open the 2-second refresh would flip the control back: hold it.
        self._busy += 1

        def done(status, message):
            self._busy -= 1
            if status == 0 and on_success is not None:
                on_success()
            elif status == system.NOT_AUTHORIZED:
                self._notify(_("Not changed: the password wasn't accepted."))
            elif status not in (0, system.CANCELLED):
                self._notify(_("Couldn't change it: {error}").format(error=message or status))
            self._revert()

        system.run_helper(args, done)

    def _refuse(self):
        # Without the root helper nothing can write these settings: say so and show the real value again.
        self._notify(NO_HELPER)
        GLib.idle_add(self._revert)

    def _revert(self):
        self.refresh(self.reader.read())
        return GLib.SOURCE_REMOVE

    def _notify(self, text, undo=None):
        # A slider drag asks many times a second; one toast with the same text is enough. One with Undo is always new.
        if undo is None and self._toast is not None and self._toast.get_title() == text:
            return
        self._toast = Adw.Toast(title=text, use_markup=False)
        if undo is not None:
            self._toast.set_button_label(_("Undo"))
            self._toast.connect("button-clicked", lambda _toast: undo())
        self._toast.connect("dismissed", self._on_toast_dismissed)
        self.toasts.add_toast(self._toast)

    def _on_toast_dismissed(self, toast):
        if self._toast is toast:
            self._toast = None

    def _tick(self):
        if not self._busy:
            self.refresh(self.reader.read())
        return GLib.SOURCE_CONTINUE

    def _on_close(self, _window):
        GLib.source_remove(self._timer)
        return False
