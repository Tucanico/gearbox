"""The Gearbox application: one window, with Gearbox's colours over libadwaita's, and the tray menu."""
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import hw  # noqa: E402
from .i18n import _  # noqa: E402
from .tray import Tray  # noqa: E402
from .window import GearboxWindow  # noqa: E402

APP_ID = "dev.tucanico.gearbox"
STYLE_DIR = Path(__file__).resolve().parent / "style"


def install_style():
    """Loads the light or dark palette to match the system setting, and switches when it changes."""
    manager = Adw.StyleManager.get_default()
    provider = Gtk.CssProvider()

    def load(*_args):
        palette = "dark.css" if manager.get_dark() else "light.css"
        provider.load_from_string((STYLE_DIR / "base.css").read_text() + (STYLE_DIR / palette).read_text())

    load()
    manager.connect("notify::dark", load)
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    return provider


class GearboxApp(Adw.Application):
    def __init__(self):
        # Command lines go to the running Gearbox, so opening it from the app grid while it sits in the tray shows the
        # window, and `--tray` (at login) starts it without one.
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.add_main_option("tray", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             _("Start in the tray, without opening the window"), None)
        self.connect("startup", self._on_startup)
        self.connect("command-line", self._on_command_line)
        self.connect("activate", self._on_activate)

    def _on_startup(self, _app):
        self._style = install_style()
        self.tray = Tray(self, hw.Reader())

    def _on_command_line(self, _app, command_line):
        if not command_line.get_options_dict().contains("tray"):
            self.activate()
        return 0

    def _on_activate(self, _app):
        # Not get_active_window(): that can be the projects window the tray opened.
        window = next((window for window in self.get_windows() if isinstance(window, GearboxWindow)), None)
        window = window or GearboxWindow(self)
        window.present()


def main():
    return GearboxApp().run(sys.argv)
