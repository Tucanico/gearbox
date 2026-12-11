import tempfile
import unittest
from pathlib import Path

from gearbox.netconfig import ConfigError, Network, load


class LoadTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "networks.json"

    def tearDown(self):
        self._tmp.cleanup()

    def test_entries_in_file_order(self):
        self.path.write_text('{"wifi": [{"label": "Router 5G", "connection": "Home-5G"},'
                             ' {"label": "Automatic", "connection": "Home"}]}')
        self.assertEqual(load(self.path), [Network("Router 5G", "Home-5G"), Network("Automatic", "Home")])

    def test_missing_file_means_none(self):
        self.assertEqual(load(self.path), [])

    def test_broken_json_is_an_error(self):
        self.path.write_text('{"wifi": [')
        with self.assertRaises(ConfigError):
            load(self.path)

    def test_wrong_shape_is_an_error(self):
        self.path.write_text('["Home"]')
        with self.assertRaises(ConfigError):
            load(self.path)

    def test_entry_without_connection_is_an_error(self):
        self.path.write_text('{"wifi": [{"label": "Automatic"}]}')
        with self.assertRaises(ConfigError):
            load(self.path)


if __name__ == "__main__":
    unittest.main()
