"""The window the tray opens: tick projects from ~/Coding and open them in VS Code."""
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, Gtk  # noqa: E402

from . import projects  # noqa: E402
from .i18n import _  # noqa: E402


class ProjectsWindow(Adw.Window):
    """Works like a modal: Esc closes it, and so does clicking another window (it loses focus). The tray may have no
    window open to put a dialog on, so this is a small window of its own."""

    @classmethod
    def show(cls, app):
        window = next((window for window in app.get_windows() if isinstance(window, cls)), None) or cls(app)
        window.present()

    def __init__(self, app):
        super().__init__(application=app, title=_("Open in VS Code"), default_width=420, default_height=640)
        self.app = app
        self.checks = {}
        self._was_active = False

        self.open_button = Gtk.Button(label=_("Open"))
        self.open_button.add_css_class("suggested-action")
        self.open_button.connect("clicked", self._on_open)
        cancel = Gtk.Button(label=_("Cancel"))
        cancel.connect("clicked", lambda _button: self.close())
        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        header.pack_start(cancel)
        header.pack_end(self.open_button)

        body = Adw.ToolbarView(content=self._content(projects.find(others=projects.load_others())))
        body.add_top_bar(header)
        self.set_content(body)

        shortcuts = Gtk.ShortcutController()
        shortcuts.add_shortcut(Gtk.Shortcut.new(Gtk.ShortcutTrigger.parse_string("Escape"),
                                                Gtk.CallbackAction.new(lambda *_args: self.close() or True)))
        self.add_controller(shortcuts)
        self.connect("notify::is-active", self._on_active)

    def _content(self, found):
        if not found:
            path = str(projects.CODING).replace(str(Path.home()), "~", 1)
            return Adw.StatusPage(title=_("No projects found"), icon_name="folder-symbolic",
                                  description=_("There are no project folders in {path}.").format(path=path))
        main = Adw.PreferencesGroup(description=_("The ticked ones open in this order."))
        others = Adw.PreferencesGroup(title=_("Others"))
        ticked = projects.load_ticked()
        for project in found:
            row = Adw.ActionRow(title=project.name, subtitle=project.place, use_markup=False)
            check = Gtk.CheckButton(valign=Gtk.Align.CENTER, active=project.path in ticked)
            check.connect("toggled", self._on_toggled)
            row.add_prefix(check)
            row.set_activatable_widget(check)
            (others if project.other else main).add(row)
            self.checks[project] = check
        self._on_toggled(None)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24, margin_top=12, margin_bottom=24,
                      margin_start=12, margin_end=12)
        for project_group, wanted in ((main, False), (others, True)):
            if any(project.other == wanted for project in found):
                box.append(project_group)
        return Gtk.ScrolledWindow(child=Adw.Clamp(maximum_size=520, child=box), hscrollbar_policy=Gtk.PolicyType.NEVER)

    def _on_toggled(self, _check):
        self.open_button.set_sensitive(any(check.get_active() for check in self.checks.values()))

    def _on_active(self, *_args):
        if self.is_active():
            self._was_active = True
        elif self._was_active:
            self.close()

    def _on_open(self, _button):
        # self.checks keeps the list's order, so BackToLife, when ticked, opens first.
        chosen = [project for project, check in self.checks.items() if check.get_active()]
        self.close()
        try:
            projects.save_ticked(chosen)
        except OSError:
            pass  # only the ticks for next time are lost; the projects still open
        projects.open_in_code(chosen, self._report)

    def _report(self, failures):
        # The window is closed by now: a desktop notification instead.
        if not failures:
            return
        notification = Gio.Notification.new(_("Couldn't open {names} in VS Code").format(
            names=", ".join(project.name for project, _reason in failures)))
        notification.set_body("\n".join(reason for _project, reason in failures))
        self.app.send_notification("gearbox-projects", notification)
