import unittest
from dataclasses import replace

from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_wire import START, FlowWire
from streamer_toolbox.core.flows.start_boxes import END_ID
from streamer_toolbox.core.learn.dice_practice import NAME, dice_steps, new_practice_flow
from streamer_toolbox.core.learn.practice_state import PracticeState


def done(state: PracticeState) -> list[bool]:
    return [step.done(state) for step in dice_steps()]


class TestDicePractice(unittest.TestCase):
    def setUp(self) -> None:
        self.flow = new_practice_flow()

    def _with(self, nodes=(), wires=(), drop_end_wire: bool = True):
        old = tuple(w for w in self.flow.wires if not (drop_end_wire and (w.source, w.target) == (START, END_ID)))
        return replace(self.flow, nodes=self.flow.nodes + tuple(nodes), wires=old + tuple(wires))

    def _whole(self, **more):
        nodes = [FlowNode("n1", "logic.random", {"lowest": "1", "highest": 6}),
                 FlowNode("n2", "popup.message", {"message": "${box.n3}"}),
                 FlowNode("n3", "text.build", {"text": "You rolled {number}", "number": "${box.n1}"})]
        return self._with(nodes, [FlowWire(START, "out", "n1"), FlowWire("n1", "done", "n2")], **more)

    def test_the_new_flow_is_off_and_has_done_nothing_yet(self) -> None:
        self.assertEqual((self.flow.name, self.flow.enabled, self.flow.folder), (NAME, False, "Practice"))
        self.assertEqual(done(PracticeState(self.flow)), [False] * 8)

    def test_each_step_is_done_by_what_was_built_in_the_editor(self) -> None:
        flow = self._whole()
        self.assertEqual(done(PracticeState(flow)), [True] * 6 + [False, False])
        self.assertEqual(done(PracticeState(flow, frozenset({"n1", "n2", "n3"}))), [True] * 7 + [False])
        self.assertEqual(done(PracticeState(flow, frozenset({"n1", "n2"}), saved=flow)), [True] * 8)

    def test_a_dice_from_1_to_100_is_not_set_yet_and_from_6_to_1_is_said(self) -> None:
        steps = dice_steps()
        state = PracticeState(self._with([FlowNode("n1", "logic.random", {})]))
        self.assertEqual((steps[0].done(state), steps[1].done(state)), (True, False))
        state = PracticeState(self._with([FlowNode("n1", "logic.random", {"lowest": 6, "highest": 1})]))
        self.assertIn("From is bigger than To", steps[1].wrong(state))

    def test_the_new_flow_has_only_start_so_a_new_box_lands_next_to_it(self) -> None:
        self.assertEqual((self.flow.nodes, self.flow.wires), ((), ()))

    def test_start_still_wired_to_end_is_said(self) -> None:
        flow = self._with([FlowNode("n1", "logic.random", {}), FlowNode(END_ID, "logic.end")],
                          [FlowWire(START, "out", "n1"), FlowWire(START, "out", END_ID)])
        self.assertIn("still wired straight to End", dice_steps()[2].wrong(PracticeState(flow)))

    def test_a_name_in_the_text_without_its_value_is_said(self) -> None:
        flow = self._with([FlowNode("n3", "text.build", {"text": "You rolled {number}"})])
        self.assertIn("+ Add value", dice_steps()[4].wrong(PracticeState(flow)))

    def test_a_typed_message_instead_of_the_wire_is_said(self) -> None:
        flow = self._whole()
        flow = replace(flow, nodes=tuple(replace(n, params={"message": "hi"}) if n.id == "n2" else n
                                         for n in flow.nodes))
        self.assertIn("wire Build text", dice_steps()[5].wrong(PracticeState(flow)))


if __name__ == "__main__":
    unittest.main()
