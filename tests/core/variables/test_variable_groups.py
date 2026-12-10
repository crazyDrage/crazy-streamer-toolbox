import inspect
import tempfile
import unittest
from pathlib import Path

from streamer_toolbox.core.actions.action_registry import ActionRegistry
from streamer_toolbox.core.flows.flow_runner import FlowRunner
from streamer_toolbox.core.flows.flow_store import FlowStore
from streamer_toolbox.core.flows.logic_actions import LogicActions
from streamer_toolbox.core.variables.boxes.delete_variables_in_group import DeleteVariablesInGroup
from streamer_toolbox.core.variables.boxes.get_variables_in_group import GetVariablesInGroup
from streamer_toolbox.core.variables.boxes.set_variable import SetVariable
from streamer_toolbox.core.variables.variable_groups import VariableGroups
from streamer_toolbox.core.variables.variable_store import VariableStore


class TestVariableGroups(unittest.IsolatedAsyncioTestCase):
    """His 12-07: "With the use of a lot of different variable names from generating strings, we need at least a
    group we can set"."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.folder = Path(self._dir.name) / "variables"

    def tearDown(self) -> None:
        self._dir.cleanup()

    async def test_set_variable_puts_it_in_a_group(self) -> None:
        variables = VariableStore(self.folder)
        box = SetVariable(variables)
        await box.run("model states", "state_kit", {"x": 1})
        await box.run("model states", "state_ann", {"x": 2})
        await box.run("", "count", 3)
        self.assertEqual(["model states"], variables.groups.names())
        self.assertEqual(["state_ann", "state_kit"], variables.groups.members("model states"))
        self.assertEqual("", variables.groups.of("count"))
        await box.run("", "state_kit", {"x": 5})  # no group given: it stays in its group
        self.assertEqual("model states", variables.groups.of("state_kit"))
        await box.run("kept", "state_kit", {"x": 9}, only_if_new=True)  # exists: keeps its value, moves
        self.assertEqual(({"x": 5}, "kept"), (variables.get("state_kit"), variables.groups.of("state_kit")))
        self.assertEqual(["kept", "model states"], await box.group_names())  # the Group field's choices

    def test_kept_through_a_restart_and_forgotten_with_the_variable(self) -> None:
        variables = VariableStore(self.folder)
        variables.set("a", 1)
        variables.set("b", 2)
        variables.groups.put("a", "g")
        variables.groups.put("b", "g")
        again = VariableStore(self.folder)
        self.assertEqual(["a", "b"], again.groups.members("g"))
        self.assertEqual(["a", "b"], again.names())  # the groups file is no variable
        again.delete("a")
        self.assertEqual(["b"], VariableStore(self.folder).groups.members("g"))
        again.groups.put("b", "")
        self.assertEqual([], VariableStore(self.folder).groups.names())

    async def test_get_and_delete_a_group_in_a_flow(self) -> None:
        """His 12-07: "I guess it would be handy" (a box to read or delete a group's variables)."""
        variables = VariableStore(self.folder)
        for name, value in (("state_kit", 1), ("state_ann", 2), ("other", 3)):
            variables.set(name, value)
        variables.groups.put("state_kit", "model states")
        variables.groups.put("state_ann", "model states")
        got = await GetVariablesInGroup(variables).run("model states")
        self.assertEqual(["state_ann", "state_kit"], got)  # his: "should only get the variable names"
        self.assertEqual([], await GetVariablesInGroup(variables).run("none"))
        actions = ActionRegistry()
        LogicActions(variables).add_to(actions)
        flow = FlowStore.parse("clean", {"label": "clean", "wires": [
            {"from": "start", "port": "out", "to": "n1"}, {"from": "n1", "port": "done", "to": "n2"}], "nodes": [
            {"id": "n1", "action": "var.set", "params": {"name": "seen", "value": "${box.n3}"}},
            {"id": "n2", "action": "var.delete_group", "params": {"group": "model states"}},
            {"id": "n3", "action": "var.get_group", "params": {"group": "model states"}}]})
        await FlowRunner(actions, variables).run(flow)
        self.assertEqual(["state_ann", "state_kit"], variables.get("seen"))  # read through a wire, no run wire
        self.assertEqual(["other", "seen"], variables.names())
        self.assertEqual([], variables.groups.names())
        self.assertEqual({"deleted": 0}, await DeleteVariablesInGroup(variables).run(""))

    async def test_get_variable_picks_names_by_group(self) -> None:
        """His 12-08: "the first value should be `group` and the second value should be `name`. The name is
        connected to the group"."""
        from streamer_toolbox.core.variables.boxes.get_variable import GetVariable
        variables = VariableStore(self.folder)
        box = GetVariable(variables)
        variables.set("count", 1)
        variables.set("state_kit", 2)
        variables.groups.put("state_kit", "settings")
        self.assertEqual(["group", "name", "field", "default"], list(inspect.signature(box.run).parameters))
        self.assertEqual({"name": "group"}, box.follows)
        registry = ActionRegistry()
        action = registry.get(registry.add_box(box, "var"))
        self.assertEqual(({"name": "group"}, True), (action.follows, "group" in action.choosers()))
        self.assertEqual(["No group", "settings"], await box.options["group"]())
        self.assertEqual(["count"], await box.options["name"]("No group"))
        self.assertEqual(["state_kit"], await box.options["name"]("settings"))
        self.assertEqual({"count": "count", "state_kit": "state_kit · settings"}, await box.options["name"]())
        self.assertEqual({"count": "count", "state_kit": "state_kit · settings"},
                         await box.options["name"]("${box.n2}"))  # only known when it runs: every variable

    async def test_get_variable_with_a_group(self) -> None:
        """His 12-07: "Variables · Get variable still needs a group to select"; 12-08: "No group" for the ones
        without one, and a name of another group doesn't count."""
        from streamer_toolbox.core.variables.boxes.get_variable import GetVariable
        variables = VariableStore(self.folder)
        variables.set("state_kit", {"x": 1})
        variables.set("count", 3)
        variables.groups.put("state_kit", "vts_chat_state")
        get = GetVariable(variables)
        self.assertEqual({"x": 1}, await get.run("vts_chat_state", "state_kit"))
        self.assertEqual(1, await get.run("vts_chat_state", "state_kit", "x"))
        self.assertEqual(3, await get.run(name="count"))  # no group: any variable, as before
        self.assertEqual(3, await get.run("No group", "count"))
        self.assertEqual("none", await get.run("vts_chat_state", "count", default="none"))  # not in it
        with self.assertRaisesRegex(KeyError, "in the group"):
            await get.run("vts_chat_state", "count")
        with self.assertRaisesRegex(KeyError, "in the group"):
            await get.run("No group", "state_kit")
        with self.assertRaisesRegex(KeyError, "no variable name"):
            await get.run("No group")

    async def test_variable_exists_goes_then_or_else(self) -> None:
        """His 12-07: "We need a check if a variable exist with trigger"."""
        from streamer_toolbox.core.variables.boxes.variable_exists import VariableExists
        variables = VariableStore(self.folder)
        variables.set("pos", {"x": 1})
        box = VariableExists(variables)
        exists = lambda name, field="", group="": box.run(group, name, field)  # noqa: E731
        self.assertEqual((True, True, False, False),
                         (await exists("pos"), await exists("pos", "x"), await exists("pos", "y"), await exists("no")))
        variables.groups.put("pos", "places")  # his "same for Variable exists": a Group
        self.assertEqual((True, False, True), (await exists("pos", group="places"), await exists("pos", group="other"),
                                               await exists("pos", "x", group="places")))
        # his 12-08: Group first, Name follows it, like Get variable; "No group": only one without a group
        variables.set("count", 3)
        self.assertEqual(["group", "name", "field"], list(inspect.signature(box.run).parameters))
        self.assertEqual({"name": "group"}, box.follows)
        self.assertEqual(["No group", "places"], await box.options["group"]())
        self.assertEqual((["count"], ["pos"]), (await box.options["name"]("No group"),
                                                await box.options["name"]("places")))
        self.assertEqual((True, False, False), (await exists("count", group="No group"),
                                                await exists("pos", group="No group"), await exists("")))
        actions = ActionRegistry()
        LogicActions(variables).add_to(actions)
        flow = FlowStore.parse("check", {"label": "check", "wires": [
            {"from": "start", "port": "out", "to": "n1"}, {"from": "n1", "port": "then", "to": "n2"},
            {"from": "n1", "port": "else", "to": "n3"}], "nodes": [
            {"id": "n1", "action": "var.exists", "params": {"name": "${box.input.name}"}},
            {"id": "n2", "action": "var.set", "params": {"name": "went", "value": "then"}},
            {"id": "n3", "action": "var.set", "params": {"name": "went", "value": "else"}}]})
        runner = FlowRunner(actions, variables)
        await runner.run(flow, inputs={"name": "pos"})
        self.assertEqual("then", variables.get("went"))
        await runner.run(flow, inputs={"name": "missing"})
        self.assertEqual("else", variables.get("went"))

    async def test_every_box_that_makes_a_variable_can_group_it(self) -> None:
        """His 12-07: "you can do all of them": Math on variable, Set field, Add to / Remove from list."""
        from streamer_toolbox.core.data.boxes.add_to_list import AddToList
        from streamer_toolbox.core.data.boxes.remove_from_list import RemoveFromList
        from streamer_toolbox.core.variables.boxes.math_on_variable import MathOnVariable
        from streamer_toolbox.core.variables.boxes.set_field import SetField
        variables = VariableStore(self.folder)
        await MathOnVariable(variables).run("kills", "kills_kit", "+", 1)
        await SetField(variables).run("positions", "pos_kit", "x", 1)
        await AddToList(variables).run("lists", "seen", "kit")
        await RemoveFromList(variables).run("", "seen", "kit")  # no group given: stays in its group
        self.assertEqual(("kills", "positions", "lists"), tuple(variables.groups.of(n)
                                                               for n in ("kills_kit", "pos_kit", "seen")))
        self.assertEqual(["kills", "lists", "positions"], await AddToList(variables).group_names())
        self.assertEqual({"kills": {"kills_kit": "kills_kit"}, "lists": {"seen": "seen"},
                          "positions": {"pos_kit": "pos_kit"}}, await AddToList(variables).names())

    async def test_writing_boxes_have_group_first_and_no_group_takes_it_out(self) -> None:
        """His 12-08: "change that one, too. The old settings can used `no group`": Set variable, Math on
        variable, Set field, Add to / Remove from list: Group, then Name (its variables); "No group" takes the
        variable out of its group, empty leaves it where it is (the old boxes)."""
        from streamer_toolbox.core.data.boxes.add_to_list import AddToList
        from streamer_toolbox.core.data.boxes.remove_from_list import RemoveFromList
        from streamer_toolbox.core.variables.boxes.math_on_variable import MathOnVariable
        from streamer_toolbox.core.variables.boxes.set_field import SetField
        from streamer_toolbox.core.variables.boxes.set_variable import SetVariable
        variables = VariableStore(self.folder)
        boxes = [SetVariable(variables), MathOnVariable(variables), SetField(variables), AddToList(variables),
                 RemoveFromList(variables)]
        variables.set("count", 1)
        variables.set("tint", 2)
        variables.groups.put("tint", "settings")
        for box in boxes:
            self.assertEqual(["group", "name"], list(inspect.signature(box.run).parameters)[:2], type(box).__name__)
            self.assertEqual({"name": "group"}, box.follows)
            self.assertEqual(["No group", "settings"], await box.options["group"]())
            self.assertEqual((["count"], ["tint"]), (await box.options["name"]("No group"),
                                                     await box.options["name"]("settings")))
        await SetVariable(variables).run("", "tint", 3)  # an old box: stays in its group
        self.assertEqual("settings", variables.groups.of("tint"))
        await SetVariable(variables).run("No group", "tint", 4)
        self.assertEqual(("", ["No group"]), (variables.groups.of("tint"), await boxes[0].options["group"]()))
        with self.assertRaisesRegex(ValueError, "no variable name"):
            await SetVariable(variables).run("settings")

    async def test_save_result_in_a_variable_with_its_group(self) -> None:
        """His 12-07: "you can add 9": "save it in a variable" gets a group (save_group in the flow file)."""
        variables = VariableStore(self.folder)
        actions = ActionRegistry()
        LogicActions(variables).add_to(actions)
        flow = FlowStore.parse("saver", {"label": "saver", "wires": [{"from": "start", "port": "out", "to": "n1"}],
                                         "nodes": [{"id": "n1", "action": "var.add", "params": {"name": "count"},
                                                    "save_as": "count_copy", "save_group": "copies"}]})
        self.assertEqual("copies", flow.nodes[0].save_group)
        self.assertEqual("copies", FlowStore.to_data(flow)["nodes"][0]["save_group"])  # kept in the file
        await FlowRunner(actions, variables).run(flow)
        self.assertEqual((1, "copies"), (variables.get("count_copy"), variables.groups.of("count_copy")))

    def test_a_broken_file_means_no_groups(self) -> None:
        path = Path(self._dir.name) / "variable_groups.json"
        path.write_text("{", encoding="utf-8")
        with self.assertLogs(level="WARNING"):
            self.assertEqual([], VariableGroups(path).names())


if __name__ == "__main__":
    unittest.main()
