"""The projects in ~/Coding, and opening them in VS Code: what the tray's "Open projects" window lists and runs."""
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from . import netconfig  # noqa: E402
from .i18n import _  # noqa: E402

CODING = Path.home() / "Coding"
# Where projects live, in the order the list shows them. A folder that holds these (Projects) isn't a project itself.
PLACES = (("", _("Coding")), ("Projects/Deployed", _("Deployed")), ("Projects/Dev", _("Dev")))
FIRST = "BackToLife"  # always first in the list, and opened first
# Projects whose VS Code folder is inside them, not the project folder itself.
OPEN_IN = {FIRST: "Code/workspace"}
# Kept beside networks.json, out of the repository: "ticked", the folders opened last time (ticked again when the
# window opens), and "others", the projects listed last under Others, as paths from ~/Coding.
SETTINGS = netconfig.CONFIG.parent / "projects.json"
COMMAND = ("code", ".")
# Each `code .` hands its folder to VS Code and ends; the next starts this long after, so the windows open in order.
GAP_SECONDS = 0.5
# If VS Code isn't running yet, the first `code .` starts it: give it time to come up before handing it the next.
STARTUP_SECONDS = 5


@dataclass(frozen=True)
class Project:
    name: str
    path: Path
    place: str
    folder: Path  # where `code .` runs
    other: bool = False  # listed last, under Others


def find(coding=CODING, others=frozenset()):
    """The projects in list order: BackToLife first, then each place's folders by name, then the same for those in
    others (paths from coding). Hidden folders, files and the folders that hold the places are left out."""
    places = [(coding / rel, label) for rel, label in PLACES]
    holders = {folder for path, _label in places for folder in (path, *path.parents)}
    found = []
    for path, label in places:
        try:
            entries = sorted(path.iterdir(), key=lambda entry: entry.name.casefold())
        except OSError:
            continue
        found += [Project(entry.name, entry, label, entry / OPEN_IN.get(entry.name, ""),
                          entry.name != FIRST and str(entry.relative_to(coding)) in others)
                  for entry in entries if entry.is_dir() and not entry.name.startswith(".") and entry not in holders]
    # A stable sort: BackToLife moves to the top and Others to the bottom; within each, the order stays.
    return sorted(found, key=lambda project: (project.name != FIRST, project.other))


def _load(path):
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _strings(data, key):
    items = data.get(key)
    return {item for item in items if isinstance(item, str)} if isinstance(items, list) else set()


def load_ticked(path=SETTINGS):
    """The project folders opened last time; nothing if the file is missing or damaged."""
    return {Path(item) for item in _strings(_load(path), "ticked")}


def load_others(path=SETTINGS):
    """The projects to list under Others, as paths from ~/Coding."""
    return _strings(_load(path), "others")


def save_ticked(chosen, path=SETTINGS):
    data = _load(path)  # keeps the Others list
    data["ticked"] = [str(project.path) for project in chosen]
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".projects-")
    with os.fdopen(fd, "w") as file:
        json.dump(data, file, indent=2)
        file.write("\n")
    os.replace(tmp, path)


def vscode_running(proc=Path("/proc")):
    """Whether VS Code runs already: its processes are all named `code`."""
    for comm in proc.glob("[0-9]*/comm"):
        try:
            if comm.read_text().strip() == "code":
                return True
        except OSError:
            continue
    return False


def open_in_code(chosen, on_done, command=COMMAND, gap=GAP_SECONDS, startup=STARTUP_SECONDS):
    """Runs `code .` in each project's folder, one after the other in the given order, then calls on_done(failures),
    a list of (project, reason)."""
    queue = list(chosen)
    failures = []
    pause = gap if vscode_running() else startup

    def launch():
        nonlocal pause
        if not queue:
            on_done(failures)
            return GLib.SOURCE_REMOVE
        project = queue.pop(0)
        launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_PIPE)
        launcher.set_cwd(str(project.folder))
        try:
            process = launcher.spawnv(list(command))
        except GLib.Error as error:
            failures.append((project, error.message))
            GLib.idle_add(launch)
            return GLib.SOURCE_REMOVE

        def finished(proc, result):
            nonlocal pause
            try:
                _ok, _out, err = proc.communicate_utf8_finish(result)
                if not proc.get_successful():
                    failures.append((project, (err or "").strip() or str(proc.get_exit_status())))
            except GLib.Error as error:
                failures.append((project, error.message))
            if not queue:
                on_done(failures)
                return
            wait, pause = pause, gap
            GLib.timeout_add(int(wait * 1000), launch)

        process.communicate_utf8_async(None, None, finished)
        return GLib.SOURCE_REMOVE

    launch()
