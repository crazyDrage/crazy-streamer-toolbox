import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.flows.flow_library import FlowLibrary
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.learn.plan_step import PlanStep
from streamer_toolbox.core.learn.practice_book import PracticeBook
from streamer_toolbox.core.variables.variable_store import VariableStore
from tests.core.learn.fake_box_names import FakeBoxNames
from tests.core.learn.test_flow_rebuild import DICE


class TestPracticeBook(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        folder = Path(self.tmp.name)
        actions = ActionRegistry()
        self.flows = FlowLibrary(FlowStore(folder / "f"), FlowStore(folder / "t"),
                                 FlowRunner(actions, VariableStore(folder / "v.json")), actions)
        self.book = PracticeBook(folder / "practices", self.flows, FakeBoxNames())

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_a_flows_practice_keeps_the_flow_as_it_was_when_it_started(self) -> None:
        self.flows.save(DICE)
        name = self.book.start(DICE)
        self.assertEqual((name, self.flows.get(name).nodes), ("practice_of_dice", ()))
        self.flows.delete("dice")  # the flow going later doesn't change the steps
        self.assertEqual(len(self.book.get(name).steps()), 5)

    def test_starting_again_goes_on_and_start_over_empties_it(self) -> None:
        name = self.book.start(DICE)
        built = replace(self.flows.get(name), nodes=(FlowNode("a", "logic.random", {"highest": 6}),))
        self.flows.save(built)
        self.book.start(DICE)
        self.assertEqual(len(self.flows.get(name).nodes), 1)
        self.book.again(name)
        self.assertEqual(self.flows.get(name).nodes, ())

    def test_learns_own_practice_and_other_flows(self) -> None:
        self.assertEqual(self.book.get("practice_dice").title, "Roll a dice")
        self.assertIsNone(self.book.get("dice"))
        self.assertTrue(self.book.can_practice(DICE))
        self.assertFalse(self.book.can_practice(replace(DICE, name="practice_of_x")))
        self.assertTrue(self.book.can_practice(replace(DICE, nodes=())))  # an empty flow: to record one

    def test_edit_the_flow_save_the_step_add_more_save_the_step(self) -> None:
        """His 11-29: a practice crafted by hand, recorded while the flow is built."""
        flow = replace(DICE, nodes=(), wires=())
        self.flows.save(flow)
        self.book.start_recording(flow)
        flow = replace(flow, nodes=(DICE.nodes[0],), wires=DICE.wires[:1])
        self.assertEqual(self.book.new_parts(flow), ["box|n1", "set|n1|highest", "wire|start|out|n1|"])
        self.book.record_step(flow, PlanStep("Roll", "Add the dice."))
        self.assertEqual(self.book.new_parts(flow), [])
        self.book.record_step(DICE, PlanStep("Show it", "The rest.", hint="Mind the {number}"))
        name = self.book.finish_recording(DICE, test_run=True)
        plan = self.book.plan(name)
        self.assertEqual([s.title for s in plan.steps], ["Roll", "Show it"])
        self.assertEqual(len(plan.steps[1].parts), 6)  # two boxes, Build text's setting, a run and two value wires
        self.assertEqual([s.title for s in self.book.get(name).steps()], ["Roll", "Show it", "Test run", "Save"])
        self.assertEqual(self.flows.get(name).nodes, ())  # the learner starts where the recording began
        self.assertIsNone(self.book.recording("dice"))

    def test_a_recording_starts_from_what_the_flow_has(self) -> None:
        self.book.start_recording(DICE)
        name = self.book.finish_recording(DICE, test_run=False)
        self.assertEqual(len(self.flows.get(name).nodes), 3)
        self.assertEqual([s.title for s in self.book.get(name).steps()], ["Save"])

    def test_an_edited_plan_is_kept(self) -> None:
        name = self.book.start(DICE)
        plan = self.book.plan(name)
        merged = PlanStep("All at once", "Build it", tuple(k for s in plan.steps for k in s.parts), "Go")
        self.book.save_plan(name, replace(plan, steps=(merged,)))
        self.assertEqual(self.book.plan(name).steps, (merged,))
        self.assertEqual(self.book.get(name).steps()[0].title, "All at once")


if __name__ == "__main__":
    unittest.main()
