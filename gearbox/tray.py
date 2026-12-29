"""The tray menu: the current mode as the tray icon, and a menu to change it. It speaks the StatusNotifierItem D-Bus
protocol that GNOME's AppIndicator extension shows, with the menu over dbusmenu, so it needs no GTK 3 and no extra
package."""
import os

import gi

gi.require_version("Dbusmenu", "0.4")
from gi.repository import Dbusmenu, Gio, GLib  # noqa: E402

from . import system  # noqa: E402
from .i18n import _  # noqa: E402
from .projects_window import ProjectsWindow  # noqa: E402
from .window import MODES, REFRESH_SECONDS  # noqa: E402

WATCHER = "org.kde.StatusNotifierWatcher"
ITEM = "org.kde.StatusNotifierItem"
ITEM_PATH = "/StatusNotifierItem"
MENU_PATH = "/MenuBar"
# How long a start waits for a tray before going on without one: at login the extension can come up after Gearbox.
TRAY_WAIT_SECONDS = 30
ITEM_XML = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
    <method name="SecondaryActivate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
    <method name="ContextMenu"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
    <method name="Scroll"><arg type="i" direction="in"/><arg type="s" direction="in"/></method>
    <signal name="NewIcon"/>
    <signal name="NewToolTip"/>
  </interface>
</node>
"""


class Tray:
    """Shown while the desktop has a tray (the watcher is on the bus). Once a tray has appeared it holds the
    application, so closing the window leaves Gearbox running here, and so does the tray going away for a while: the
    icon comes back with it. Quit in the menu ends it. With no tray at all, Gearbox ends when its window closes."""

    def __init__(self, app, reader):
        self.app = app
        self.reader = reader
        self.profile = None
        # Held from the start, or `--tray` would end before the watcher answers; released if no tray appears in time.
        app.hold()
        self._held = True
        self._name_owned = False
        self._watcher_up = False
        self._seen_tray = False
        GLib.timeout_add_seconds(TRAY_WAIT_SECONDS, self._give_up)
        self._bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self._name = f"{ITEM}-{os.getpid()}-1"

        modes = [name for name in reader.read().profiles if name != "custom"]
        self._mode_items = {}
        self._server = Dbusmenu.Server.new(MENU_PATH)
        self._server.set_root(self._menu(modes))

        info = Gio.DBusNodeInfo.new_for_xml(ITEM_XML).interfaces[0]
        self._bus.register_object(ITEM_PATH, info, self._on_call, self._on_get, None)
        Gio.bus_own_name_on_connection(self._bus, self._name, Gio.BusNameOwnerFlags.NONE, self._on_name, None)
        # The extension can start after Gearbox, or come back when GNOME Shell restarts: register each time it appears.
        Gio.bus_watch_name_on_connection(self._bus, WATCHER, Gio.BusNameWatcherFlags.NONE,
                                         self._on_watcher_up, self._on_watcher_down)
        self.refresh()
        GLib.timeout_add_seconds(REFRESH_SECONDS, self.refresh)

    # --- menu ---

    def _menu(self, modes):
        root = Dbusmenu.Menuitem.new()
        for name in modes:
            item = self._item(MODES.get(name, (name,))[0], self._on_mode, name)
            item.property_set(Dbusmenu.MENUITEM_PROP_TOGGLE_TYPE, Dbusmenu.MENUITEM_TOGGLE_RADIO)
            root.child_append(item)
            self._mode_items[name] = item
        separator = Dbusmenu.Menuitem.new()
        separator.property_set(Dbusmenu.MENUITEM_PROP_TYPE, Dbusmenu.CLIENT_TYPES_SEPARATOR)
        root.child_append(separator)
        root.child_append(self._item(_("Open projects in VS Code…"), lambda *_args: ProjectsWindow.show(self.app)))
        root.child_append(self._item(_("Open Gearbox"), lambda *_args: self.app.activate()))
        root.child_append(self._item(_("Quit"), lambda *_args: self.app.quit()))
        return root

    @staticmethod
    def _item(label, handler, *args):
        item = Dbusmenu.Menuitem.new()
        item.property_set(Dbusmenu.MENUITEM_PROP_LABEL, label)
        item.connect("item-activated", handler, *args)
        return item

    def _on_mode(self, _item, _timestamp, mode):
        if mode == self.profile:
            return
        if not system.helper_installed():
            self._tell(system.NO_HELPER)
            return

        def done(status, message):
            problem = system.problem(status, message)
            if problem is not None:
                self._tell(problem)
            self.refresh()

        system.run_helper(["set", "mode", mode], done)

    def _tell(self, text):
        # The tray has no window for a toast: a desktop notification instead.
        self.app.send_notification("gearbox-tray", Gio.Notification.new(text))

    def refresh(self):
        profile = self.reader.profile()
        if profile != self.profile:
            self.profile = profile
            for name, item in self._mode_items.items():
                item.property_set_int(Dbusmenu.MENUITEM_PROP_TOGGLE_STATE,
                                      Dbusmenu.MENUITEM_TOGGLE_STATE_CHECKED if name == profile
                                      else Dbusmenu.MENUITEM_TOGGLE_STATE_UNCHECKED)
            for signal in ("NewIcon", "NewToolTip"):
                self._bus.emit_signal(None, ITEM_PATH, ITEM, signal, None)
        return GLib.SOURCE_CONTINUE

    # --- StatusNotifierItem ---

    def _on_get(self, _bus, _sender, _path, _interface, prop):
        label, icon = MODES.get(self.profile, (_("Unknown"), "emblem-system-symbolic"))
        values = {
            "Category": GLib.Variant("s", "Hardware"),
            "Id": GLib.Variant("s", "gearbox"),
            "Title": GLib.Variant("s", _("Gearbox")),
            "Status": GLib.Variant("s", "Active"),
            "IconName": GLib.Variant("s", icon),
            "ToolTip": GLib.Variant("(sa(iiay)ss)", ("", [], _("Gearbox"), label)),
            "ItemIsMenu": GLib.Variant("b", True),
            "Menu": GLib.Variant("o", MENU_PATH),
        }
        return values.get(prop)

    def _on_call(self, _bus, _sender, _path, _interface, method, _params, invocation):
        if method in ("Activate", "SecondaryActivate"):
            self.app.activate()
        invocation.return_value(None)

    def _on_name(self, _bus, _name):
        self._name_owned = True
        self._register()

    def _on_watcher_up(self, _bus, _name, _owner):
        self._watcher_up = True
        self._seen_tray = True
        if not self._held:
            self.app.hold()
            self._held = True
        self._register()

    def _on_watcher_down(self, _bus, _name):
        # Keep running: GNOME turns extensions off on the lock screen, and releasing here made Gearbox quit at every
        # screen lock (29 Dec 2026). _on_watcher_up registers the icon again when the tray is back.
        self._watcher_up = False

    def _give_up(self):
        # No tray since starting: let Gearbox end when its window closes, as it would on a desktop without one.
        if not self._seen_tray and self._held:
            self.app.release()
            self._held = False
        return GLib.SOURCE_REMOVE

    def _register(self):
        if self._name_owned and self._watcher_up:
            self._bus.call(WATCHER, "/StatusNotifierWatcher", WATCHER, "RegisterStatusNotifierItem",
                           GLib.Variant("(s)", (self._name,)), None, Gio.DBusCallFlags.NONE, -1, None, None)
