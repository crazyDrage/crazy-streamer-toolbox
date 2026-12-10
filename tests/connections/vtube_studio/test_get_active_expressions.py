import unittest

from streamer_toolbox.connections.vtube_studio.boxes.get_active_expressions import GetActiveExpressions


class TestGetActiveExpressions(unittest.IsolatedAsyncioTestCase):
    async def test_the_ones_on_and_all(self) -> None:
        """His 12-07: the model's toggles (outfit, arm, wings) for a saved model state."""
        async def request(kind: str, data: dict | None = None) -> dict:
            self.assertEqual(("ExpressionStateRequest", {"details": False}), (kind, data))
            return {"expressions": [{"file": "Outfit.exp3.json", "active": True},
                                    {"file": "Wing.exp3.json", "active": False},
                                    {"file": "Arm 1.exp3.json", "active": True}]}
        self.assertEqual({"expressions": ["Outfit.exp3.json", "Arm 1.exp3.json"],
                          "all": ["Outfit.exp3.json", "Wing.exp3.json", "Arm 1.exp3.json"]},
                         await GetActiveExpressions(request).run())


if __name__ == "__main__":
    unittest.main()
