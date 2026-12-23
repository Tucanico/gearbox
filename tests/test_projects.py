import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from gi.repository import GLib

from gearbox import projects


def folders(root, *names):
    for name in names:
        (root / name).mkdir(parents=True)


class FindTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.coding = Path(tmp.name)

    def names(self):
        return [(project.name, project.place) for project in projects.find(self.coding)]

    def test_backtolife_first_then_each_place_by_name(self):
        folders(self.coding, "zebra", "BackToLife", "Are They Any Good", "Projects/Deployed/Gearbox",
                "Projects/Deployed/bad Jokes", "Projects/Dev/Autonoma")
        self.assertEqual(self.names(), [
            ("BackToLife", "Coding"), ("Are They Any Good", "Coding"), ("zebra", "Coding"),
            ("bad Jokes", "Deployed"), ("Gearbox", "Deployed"), ("Autonoma", "Dev")])

    def test_backtolife_is_first_wherever_it_is(self):
        folders(self.coding, "Alpha", "Projects/Dev/BackToLife")
        self.assertEqual(self.names()[0], ("BackToLife", "Dev"))

    def test_hidden_folders_files_and_the_projects_folder_are_left_out(self):
        folders(self.coding, ".git", "Projects/Deployed/.cache", "Projects/Deployed/Gearbox", "Projects/Other")
        (self.coding / ".filenignore").write_text("")
        (self.coding / "Projects/Deployed/notes.txt").write_text("")
        self.assertEqual(self.names(), [("Gearbox", "Deployed")])

    def test_backtolife_opens_in_its_workspace_the_others_in_their_own_folder(self):
        folders(self.coding, "BackToLife/Code/workspace", "Projects/Deployed/Gearbox")
        first, gearbox = projects.find(self.coding)
        self.assertEqual(first.folder, self.coding / "BackToLife/Code/workspace")
        self.assertEqual(gearbox.folder, gearbox.path)

    def test_others_go_last_in_the_same_order_and_backtolife_stays_first(self):
        folders(self.coding, "BackToLife", "Are They Any Good", "Projects/Deployed/Bad Jokes",
                "Projects/Deployed/Gearbox", "Projects/Dev/Autonoma", "Projects/Dev/Arda Archive")
        others = {"BackToLife", "Are They Any Good", "Projects/Deployed/Bad Jokes", "Projects/Dev/Autonoma", "Nope"}
        found = projects.find(self.coding, others)
        self.assertEqual([(project.name, project.other) for project in found], [
            ("BackToLife", False), ("Gearbox", False), ("Arda Archive", False),
            ("Are They Any Good", True), ("Bad Jokes", True), ("Autonoma", True)])

    def test_saving_the_ticks_keeps_the_others_list(self):
        saved = self.coding / "projects.json"
        saved.write_text('{"others": ["Projects/Dev/Autonoma"], "ticked": ["/old"]}')
        folders(self.coding, "BackToLife")
        projects.save_ticked(projects.find(self.coding), saved)
        self.assertEqual(projects.load_others(saved), {"Projects/Dev/Autonoma"})
        self.assertEqual(projects.load_ticked(saved), {self.coding / "BackToLife"})
        saved.write_text('{"others": "Autonoma"}')
        self.assertEqual(projects.load_others(saved), set())

    def test_the_ticks_are_kept_for_next_time(self):
        saved = self.coding / "config/gearbox/projects.json"
        self.assertEqual(projects.load_ticked(saved), set())
        folders(self.coding, "BackToLife", "Projects/Dev/Autonoma")
        found = projects.find(self.coding)
        projects.save_ticked(found, saved)
        self.assertEqual(projects.load_ticked(saved), {project.path for project in found})
        for damaged in ("{", "[]", '{"ticked": 3}'):
            saved.write_text(damaged)
            self.assertEqual(projects.load_ticked(saved), set())

    def test_a_missing_place_is_skipped(self):
        folders(self.coding, "BackToLife")
        self.assertEqual(self.names(), [("BackToLife", "Coding")])
        self.assertEqual(projects.find(self.coding / "nowhere"), [])


class OpenTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        folders(self.root, "BackToLife/Code/workspace", "Projects/Deployed/Gearbox", "Projects/Dev/Autonoma")
        self.log = self.root / "log"
        patcher = mock.patch.object(projects, "vscode_running", return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def open(self, chosen, command):
        loop = GLib.MainLoop()
        result = []

        def done(failures):
            result.append(failures)
            loop.quit()

        projects.open_in_code(chosen, done, command=command, gap=0, startup=0)
        if not result:  # with nothing to open, done() has already run
            timeout = GLib.timeout_add_seconds(10, loop.quit)
            loop.run()
            GLib.source_remove(timeout)
        return result[0]

    def test_each_runs_in_its_own_folder_in_the_given_order(self):
        chosen = projects.find(self.root)
        record = [sys.executable, "-c", "import os, sys; open(sys.argv[1], 'a').write(os.getcwd() + '\\n')",
                  str(self.log)]
        self.assertEqual(self.open(chosen, record), [])
        self.assertEqual(self.log.read_text().split("\n")[:-1], [str(project.folder) for project in chosen])
        self.assertEqual(chosen[0].name, "BackToLife")

    def test_failures_are_reported_and_the_rest_still_open(self):
        chosen = projects.find(self.root)
        failures = self.open(chosen, [sys.executable, "-c", "import sys; sys.stderr.write('no'); sys.exit(3)"])
        self.assertEqual(failures, [(project, "no") for project in chosen])
        missing = self.open(chosen[:1], [str(self.root / "no-such-command")])
        self.assertEqual([project for project, _reason in missing], chosen[:1])

    def test_nothing_chosen_ends_at_once(self):
        self.assertEqual(self.open([], ["false"]), [])


class RunningTest(unittest.TestCase):
    def test_vscode_is_found_by_process_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            folders(proc, "12", "34", "self")
            (proc / "12/comm").write_text("bash\n")
            self.assertFalse(projects.vscode_running(proc))
            (proc / "34/comm").write_text("code\n")
            self.assertTrue(projects.vscode_running(proc))


if __name__ == "__main__":
    unittest.main()
