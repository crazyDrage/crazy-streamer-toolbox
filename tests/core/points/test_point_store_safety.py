import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from streamer_toolbox.core.points.point_earner import PointEarner
from streamer_toolbox.core.points.point_history import PointHistory
from streamer_toolbox.core.points.point_rules import PointRules
from streamer_toolbox.core.points.point_store import PointStore


class TestPointStoreSafety(unittest.IsolatedAsyncioTestCase):
    """His 11-24 "the points system needs work": a rename keeps the points, a damaged file never wipes them, and
    every change can be looked up."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name) / "points"
        self.path = self.folder / "points.json"
        self.history = PointHistory(self.folder / "history.jsonl", now=lambda: datetime(2026, 11, 24, 14, 2, 5))

    def tearDown(self) -> None:
        self._dir.cleanup()

    def store(self) -> PointStore:
        return PointStore(self.path, self.history)

    def test_a_renamed_viewer_keeps_the_points_and_the_old_name_is_free_again(self) -> None:
        store = self.store()
        store.add("alice", 50, user_id="1")
        self.assertEqual(store.add("Bob", 5, user_id="1"), 55)  # alice is called Bob now: same viewer
        self.assertEqual((store.get("bob"), store.get("alice")), (55, 0))  # boxes without an id find the new name
        self.assertEqual(store.add("alice", 3, user_id="2"), 3)  # someone new took the name: their own points
        self.assertEqual(store.get("bob", user_id="1"), 55)
        self.assertEqual(store.all(), [{"user": "Bob", "platform": "twitch", "points": 55, "user_id": "1"},
                                       {"user": "alice", "platform": "twitch", "points": 3, "user_id": "2"}])
        again = self.store()  # the ids and names are kept in the file
        self.assertEqual((again.get("Bob"), again.get("alice"), again.get("x", user_id="1")), (55, 3, 55))

    def test_points_kept_by_name_move_to_the_id_once_it_is_known(self) -> None:
        self.folder.mkdir(parents=True)
        self.path.write_text(json.dumps({"twitch:kit": {"name": "Kit", "platform": "twitch", "points": 40}}),
                             encoding="utf-8")  # a file from before ids
        store = self.store()
        self.assertEqual(store.get("kit", user_id="7"), 40)  # the old entry still answers
        store.add("kit", 1, user_id="7")
        self.assertEqual(store.add("Kitsune", 1, user_id="7"), 42)  # renamed after the move: still the same
        self.assertEqual([one["user_id"] for one in store.all()], ["7"])

    def test_a_name_only_entry_nobody_points_at_is_never_reset(self) -> None:
        store = self.store()
        store.add("bob", 20)  # by name only
        store.add("alice", 5, user_id="1")
        store.add("bob", 1, user_id="1")  # alice renamed to bob: the old name-only bob isn't hers
        store.add("carol", 0, user_id="1")  # and renamed again: "bob" is free
        self.assertEqual(store.add("bob", 1), 21)  # the old bob's 20 are still there

    def test_a_damaged_file_is_kept_aside_and_never_overwritten_with_nothing(self) -> None:
        self.folder.mkdir(parents=True)
        self.path.write_text('{"twitch:kit": {"name": "Kit", "points": 40', encoding="utf-8")  # cut off
        store = self.store()
        self.assertIn("points.json was damaged: nothing in it could be read", store.problem)
        aside = [path.name for path in self.folder.glob("points.damaged-*.json")]
        self.assertEqual(len(aside), 1)
        self.assertIn(aside[0], store.problem)
        store.add("vex", 10)  # the toolbox goes on; the damaged one stays for him to look at
        self.assertEqual((self.folder / aside[0]).read_text(encoding="utf-8")[:13], '{"twitch:kit"')

    def test_some_damaged_viewers_are_named_and_the_rest_kept(self) -> None:
        self.folder.mkdir(parents=True)
        self.path.write_text(json.dumps({"twitch:kit": {"name": "Kit", "points": 40}, "twitch:x": "oops"}),
                             encoding="utf-8")
        store = self.store()
        self.assertIn("1 of 2 viewers could not be read", store.problem)
        self.assertEqual(store.get("kit"), 40)
        self.assertEqual(self.store().problem, "")  # a good file after that: no warning next time

    def test_an_unreadable_file_is_not_written_to(self) -> None:
        self.folder.mkdir(parents=True)
        self.path.write_text("{}", encoding="utf-8")
        original = Path.read_text  # reading it fails, like a file locked by another program

        def refuse(path: Path, *args, **kwargs) -> str:
            if path == self.path:
                raise PermissionError("in use by another program")
            return original(path, *args, **kwargs)

        Path.read_text = refuse
        try:
            store = self.store()
        finally:
            Path.read_text = original
        self.assertIn("could not be read (in use by another program)", store.problem)
        store.add("kit", 10)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{}")  # untouched

    async def test_every_change_is_in_the_history_with_why(self) -> None:
        store = self.store()
        earner = PointEarner(store, PointRules.from_dict({"enabled": True, "per_time": 10, "on_follow": 50}))
        await earner.handle("twitch.chat", {"user": "Kit", "user_login": "kit", "user_id": "7", "platform": "twitch"})
        await earner.handle("twitch.follow", {"user": "Kit", "user_login": "kit", "user_id": "7",
                                              "platform": "twitch"})
        await earner.pay()
        store.spend("kitsune", 25, user_id="7", why="flow")  # renamed in between: the same history
        store.set("kitsune", 0, user_id="7", why="by hand")
        store.spend("kitsune", 5, user_id="7", why="flow")  # not enough: nothing changes, nothing written
        self.assertEqual([(one["change"], one["points"], one["why"]) for one in store.history.of("twitch", "", "7")],
                         [(-35, 0, "by hand"), (-25, 35, "flow"), (10, 60, "time"), (50, 50, "follow")])
        first = store.history.of("twitch", "kit")[0]  # by name: the lines written before the rename
        self.assertEqual((first["at"], first["user"]), ("2026-11-24T14:02:05", "kit"))
        store.remove("kitsune", user_id="7", why="removed by hand")
        self.assertEqual(store.history.of("twitch", "", "7", count=1)[0]["why"], "removed by hand")

    def test_the_history_stays_bounded(self) -> None:
        import streamer_toolbox.core.points.point_history as module
        limit, module.LIMIT = module.LIMIT, 300
        try:
            store = self.store()
            for _ in range(20):
                store.add("kit", 1, why="time")
        finally:
            module.LIMIT = limit
        files = sorted(path.name for path in self.folder.glob("history*.jsonl"))
        self.assertEqual(files, ["history.jsonl", "history.old.jsonl"])
        self.assertLess((self.folder / "history.jsonl").stat().st_size, 700)
        self.assertEqual(store.history.of("twitch", "kit", count=1)[0]["points"], 20)


if __name__ == "__main__":
    unittest.main()
