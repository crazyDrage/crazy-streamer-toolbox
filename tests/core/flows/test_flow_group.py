import tomllib
import unittest
from dataclasses import replace

import tomlkit

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_group import FlowGroup
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.gui.components.flow_editor.flow_box_view import _group_from
from streamer_toolbox.gui.components.flow_editor.flow_draft import FlowDraft


class TestFlowGroup(unittest.TestCase):
    """His round 83: a box belongs to a group when its middle is inside the area."""

    def test_holds_a_point_inside_the_open_area(self) -> None:
        group = FlowGroup("g1", box=(100.0, 100.0), size=(200.0, 100.0))
        self.assertTrue(group.holds((150.0, 150.0)))
        self.assertTrue(group.holds((300.0, 200.0)))  # on the edge
        self.assertFalse(group.holds((301.0, 150.0)))
        self.assertFalse(group.holds((150.0, 99.0)))

    def test_folded_it_keeps_its_boxes_and_open_it_forgets_them(self) -> None:
        """His 12-02: a folded group moved over other boxes took them in and hid them."""
        folded = FlowGroup("g1", folded=True, members=("n1", "n2"))
        data = FlowStore.to_data(Flow("f", "F", groups=(folded, replace(folded, id="g2", folded=False))))
        self.assertEqual([["n1", "n2"], None], [g.get("members") for g in data["groups"]])
        back = FlowStore.parse("f", tomllib.loads(tomlkit.dumps(data)))
        self.assertEqual((("n1", "n2"), None), tuple(g.members for g in back.groups))

    def test_an_older_folded_group_finds_its_boxes_by_its_area_once(self) -> None:
        back = FlowStore.parse("f", {"label": "F", "groups": [{"id": "g1", "folded": True}]})
        self.assertIsNone(back.groups[0].members)
        self.assertEqual(("n3",), _group_from({"id": "g1", "folded": True, "members": ["n3"]}).members)
        self.assertIsNone(_group_from({"id": "g1", "folded": False, "members": ["n3"]}).members)

    def test_a_draft_numbers_its_groups(self) -> None:
        draft = FlowDraft("f", "F")
        self.assertEqual(draft.add_group((10.0, 20.0)).id, "g1")
        self.assertEqual(draft.add_group((0.0, 0.0)).id, "g2")
        self.assertEqual(draft.group("g1").box, (10.0, 20.0))
        self.assertEqual(draft.to_flow().groups, tuple(draft.groups))
        self.assertEqual(FlowDraft.from_flow(draft.to_flow()).groups, draft.groups)


if __name__ == "__main__":
    unittest.main()
