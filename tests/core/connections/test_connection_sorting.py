import importlib
import inspect
import unittest
from pathlib import Path
from types import SimpleNamespace

import streamer_toolbox.connections
from streamer_toolbox.core.connections.connection_kinds import KIND_TITLES, kind_title
from streamer_toolbox.core.connections.connection_sorting import (BY_NAME, BY_STATE, BY_TYPE, sorted_connections,
                                                                  sorted_groups)
from streamer_toolbox.core.connections.connection_state import ConnectionState
from streamer_toolbox.core.interfaces.connection import Connection


def connection(title: str, kind: str = "", state: ConnectionState = ConnectionState.OFF) -> SimpleNamespace:
    return SimpleNamespace(id=title.lower(), title=title, kind=kind, status=SimpleNamespace(state=state))


TWITCH = connection("Twitch", "platform", ConnectionState.CONNECTED)
OBS = connection("OBS", "streaming_software", ConnectionState.ERROR)
VTS = connection("VTube Studio", "avatar", ConnectionState.CONNECTED)
LAMP = connection("lamp", "smart_home")
OLD = connection("Anything")  # a plugin without a kind
ALL = [TWITCH, OBS, VTS, LAMP, OLD]


class TestConnectionSorting(unittest.TestCase):
    def test_by_name_one_group_without_a_title(self) -> None:
        self.assertEqual([("", "", [OLD, LAMP, OBS, TWITCH, VTS])], sorted_groups(ALL, BY_NAME))
        self.assertEqual(sorted_connections(ALL, "something old"), [OLD, LAMP, OBS, TWITCH, VTS])

    def test_by_type_known_kinds_first_a_plugins_own_then_other(self) -> None:
        groups = sorted_groups(ALL, BY_TYPE)
        self.assertEqual(["Streaming platforms", "Streaming software", "Avatars", "Smart home", "Other"],
                         [title for _, title, _ in groups])
        self.assertEqual([OLD], groups[-1][2])

    def test_by_connected_in_state_order_empty_groups_left_out(self) -> None:
        groups = sorted_groups(ALL, BY_STATE)
        self.assertEqual([("connected", "Connected", [TWITCH, VTS]), ("error", "Not connected", [OBS]),
                          ("off", "Off", [OLD, LAMP])], groups)
        self.assertEqual([TWITCH, VTS, OBS, OLD, LAMP], sorted_connections(ALL, BY_STATE))

    def test_kind_titles(self) -> None:
        self.assertEqual("Other", kind_title(""))
        self.assertEqual("Heart rate", kind_title("heart_rate"))

    def test_every_built_in_connection_has_a_known_kind(self) -> None:
        folder = Path(streamer_toolbox.connections.__file__).parent
        found = 0
        for file in sorted(folder.glob("*_connection.py")):
            module = importlib.import_module(f"streamer_toolbox.connections.{file.stem}")
            for _, cls in inspect.getmembers(module, inspect.isclass):
                if issubclass(cls, Connection) and cls.__module__ == module.__name__ and not inspect.isabstract(cls):
                    found += 1
                    self.assertIn(cls.kind, KIND_TITLES, cls.__name__)
        self.assertGreaterEqual(found, 26)


if __name__ == "__main__":
    unittest.main()
