import unittest
from dataclasses import replace

from streamer_toolbox.core.flows.flow import Flow
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_trigger import FlowTrigger
from streamer_toolbox.core.flows.flow_wire import START, FlowWire
from streamer_toolbox.core.learn.flow_rebuild import FlowRebuild
from streamer_toolbox.core.learn.practice_state import PracticeState
from tests.core.learn.fake_box_names import FakeBoxNames

DICE = Flow("dice", "Dice", folder="Mine", nodes=(
    FlowNode("n1", "logic.random", {"lowest": 1, "highest": 6}),
    FlowNode("n3", "popup.message", {"message": "${box.n2}"}),
    FlowNode("n2", "text.build", {"text": "You rolled {number}", "number": "${box.n1}"}),
), wires=(FlowWire(START, "out", "n1"), FlowWire("n1", "done", "n3")))


def _rebuild(target: Flow = DICE) -> FlowRebuild:
    return FlowRebuild("practice_of_" + target.name, FlowRebuild.made_from(target, FakeBoxNames()), FakeBoxNames())


def _steps(target: Flow = DICE) -> list:
    return _rebuild(target).steps()


def _done(flow: Flow, ran: frozenset[str] = frozenset(), saved: Flow | None = None) -> list[bool]:
    state = PracticeState(flow, ran, saved)
    return [step.done(state) for step in _steps()]


class TestFlowRebuild(unittest.TestCase):
    def test_the_steps_go_box_by_box_as_it_runs_with_a_source_before_its_reader(self) -> None:
        """Build text gives Show message its text, so it comes before it although no run wire reaches it."""
        self.assertEqual([s.title for s in _steps()],
                         ["logic.random", "text.build", "popup.message", "Test run", "Save"])

    def test_the_practice_flow_starts_empty_switched_off_and_not_a_box_elsewhere(self) -> None:
        flow = _rebuild().new_flow()
        self.assertEqual((flow.name, flow.nodes, flow.wires, flow.enabled, flow.as_box, flow.folder),
                         ("practice_of_dice", (), (), False, False, "Practice"))

    def test_each_setting_and_wire_is_a_part_that_ticks_itself_off(self) -> None:
        empty = _rebuild().new_flow()
        flow = replace(empty, nodes=(FlowNode("a", "logic.random", {"highest": 6}),))
        parts = _steps()[0].parts(PracticeState(flow))
        self.assertEqual([done for _, done in parts], [True, True, False])  # added, To 6, run wire Start → it
        self.assertIn("**highest** `6`", parts[1][0])
        self.assertFalse(any("lowest" in text for text, _ in parts))  # From 1 is the default: no part for it
        flow = replace(flow, wires=(FlowWire(START, "out", "a"),))
        self.assertEqual(_done(flow)[:2], [True, False])

    def test_other_ids_and_another_order_still_count(self) -> None:
        built = replace(_rebuild().new_flow(), nodes=(
            FlowNode("x9", "text.build", {"text": "You rolled {number}", "number": "${box.x7}"}),
            FlowNode("x8", "popup.message", {"message": "${box.x9}"}),
            FlowNode("x7", "logic.random", {"lowest": "1", "highest": "6"}),
        ), wires=(FlowWire(START, "out", "x7"), FlowWire("x7", "done", "x8")))
        self.assertEqual(_done(built), [True, True, True, False, False])
        self.assertEqual(_done(built, frozenset({"x7", "x8", "x9"}), built), [True] * 5)

    def test_a_value_wire_from_the_wrong_box_is_not_ticked(self) -> None:
        built = replace(_rebuild().new_flow(), nodes=(
            FlowNode("a", "logic.random", {"highest": 6}),
            FlowNode("b", "text.build", {"text": "You rolled {number}", "number": "${box.c}"}),
            FlowNode("c", "popup.message", {"message": "${box.b}"}),
        ), wires=(FlowWire(START, "out", "a"), FlowWire("a", "done", "c")))
        self.assertEqual(_done(built)[:3], [True, False, True])

    def test_a_trigger_is_a_step_of_its_own_with_its_settings(self) -> None:
        target = Flow("hi", "Hi", triggers=(FlowTrigger("twitch.chat", {"message": "!hi", "reward_id": "x"}, "t1"),),
                      nodes=(FlowNode("n1", "popup.message", {"message": "${box.t1.user}"}),),
                      wires=(FlowWire("t1", "out", "n1"),))
        steps = _steps(target)
        self.assertEqual([s.title for s in steps], ["Trigger: twitch.chat", "popup.message", "Test run", "Save"])
        mine = replace(_rebuild(target).new_flow(),
                       triggers=(FlowTrigger("twitch.chat", {"message": "!hi"}, "t4"),),
                       nodes=(FlowNode("m", "popup.message", {"message": "${box.t4.user}"}),),
                       wires=(FlowWire("t4", "out", "m"),))
        state = PracticeState(mine)
        self.assertEqual([len(steps[0].parts(state)), steps[0].done(state), steps[1].done(state)], [2, True, True])

    def test_no_test_run_step_when_a_box_uses_a_program(self) -> None:
        target = replace(DICE, nodes=(*DICE.nodes, FlowNode("n4", "obs.scene", {"scene": "x"})))
        self.assertNotIn("Test run", [s.title for s in _steps(target)])
        self.assertIn("Test run wasn't one of the steps", _rebuild(target).practice().done)

    def test_two_boxes_of_one_kind_are_numbered(self) -> None:
        target = Flow("two", "Two", nodes=(FlowNode("a", "popup.message", {"message": "1"}),
                                           FlowNode("b", "popup.message", {"message": "2"})),
                      wires=(FlowWire(START, "out", "a"), FlowWire("a", "done", "b")))
        self.assertEqual([s.title for s in _steps(target)][:2], ["popup.message 1", "popup.message 2"])

    def test_a_box_the_flow_doesnt_have_gets_a_hint(self) -> None:
        mine = replace(_rebuild().new_flow(), nodes=(FlowNode("z", "obs.scene"),))
        self.assertIn("isn't in the flow you are building", _steps()[0].wrong(PracticeState(mine)))


if __name__ == "__main__":
    unittest.main()
