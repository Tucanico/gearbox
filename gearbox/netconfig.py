"""The Wi-Fi connections Gearbox offers, from a small JSON file in the user's config folder.

The file lives outside the repository so network names stay private:
    {"wifi": [{"label": "Router 5G", "connection": "Home-5G"}, ...]}
"label" is what the window shows; "connection" is the NetworkManager connection's name.
"""
import json
import os
from dataclasses import dataclass
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "gearbox" / "networks.json"


@dataclass(frozen=True)
class Network:
    label: str
    connection: str


class ConfigError(Exception):
    pass


def load(path=CONFIG):
    """The configured connections, in file order. A missing file means none."""
    try:
        data = json.loads(Path(path).read_text())
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as error:
        raise ConfigError(str(error)) from error
    entries = data.get("wifi") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise ConfigError('expected {"wifi": [...]}')
    networks = []
    for entry in entries:
        if not (isinstance(entry, dict) and isinstance(entry.get("label"), str)
                and isinstance(entry.get("connection"), str)):
            raise ConfigError('every entry needs a "label" and a "connection"')
        networks.append(Network(entry["label"], entry["connection"]))
    return networks
