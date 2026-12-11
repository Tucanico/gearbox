"""The Gearbox application: one window, with Gearbox's colours over libadwaita's."""
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk  # noqa: E402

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
        super().__init__(application_id=APP_ID)
        self.connect("startup", self._on_startup)
        self.connect("activate", self._on_activate)

    def _on_startup(self, _app):
        self._style = install_style()

    def _on_activate(self, _app):
        window = self.get_active_window() or GearboxWindow(self)
        window.present()


def main():
    return GearboxApp().run(sys.argv)
