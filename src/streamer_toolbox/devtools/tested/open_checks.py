from collections.abc import Collection

from streamer_toolbox.core.testing.test_item import BOX, CONNECTION
from streamer_toolbox.core.testing.test_list import CHECKS, TestList
from streamer_toolbox.devtools.tested.flow_checks import FlowChecks

CONNECTION_OF = {"vts": "vtube_studio"}  # a box's first name part where it isn't its connection's id
A_FLOW = f"{BOX}:flow."                  # another flow used as a box: it has no row of its own


class OpenChecks:
    """His 11-23: "If you noticed me using a box that needs one of the 3 columns (or just WIP), ask me about it" and
    "write code for you to find what still needs testing to save tokens". Reads his flows and the test record,
    changes nothing, and gives only what is open: per flow, the boxes and triggers by the checks they lack. A thing
    in several flows is listed once, with how many more have it."""

    def __init__(self, tested: TestList, flows: FlowChecks, parked: Collection[str] = ()) -> None:
        self._tested = tested
        self._flows = flows
        self._parked = parked  # the WIP boxes' action names

    def report(self, names: list[str]) -> list[str]:
        """The lines to show for these flows; no names: all of them."""
        found, missing = self._flows.find(names) if names else (self._flows.all(), [])
        lines = [f"no flow {name!r}" for name in missing]
        keys = FlowChecks.keys(found)
        by_flow: dict[str, dict[str, list[str]]] = {}
        for key, labels in keys.items():
            lacks = self._lacks(key)
            if lacks:
                more = f" (+{len(labels) - 1})" if len(labels) > 1 else ""
                by_flow.setdefault(labels[0], {}).setdefault(lacks, []).append(self._name(key) + more)
        for label in sorted(by_flow, key=str.casefold):
            lines.append(label)
            lines += [f"  {lacks}: {', '.join(sorted(things, key=str.casefold))}"
                      for lacks, things in sorted(by_flow[label].items())]
        count = sum(len(things) for groups in by_flow.values() for things in groups.values())
        lines.append(f"{count} open in {len(by_flow)} of {len(found)} flows" if count
                     else f"nothing open in {len(found)} flows")
        return lines

    def _name(self, key: str) -> str:
        return self._tested.title(key) or key

    def _lacks(self, key: str) -> str:
        """What is open on it, in words ("WIP, Usable"); "" when nothing is."""
        if key.startswith(A_FLOW):
            return ""
        if not self._tested.title(key):
            return "no row in the record"
        checks = self._tested.checks(key)
        open_checks = [title for check, title in CHECKS.items() if not checks[check]]
        name = key.partition(":")[2]
        marks = ["WIP"] if name in self._parked else []
        first = name.partition(".")[0]
        connection = f"{CONNECTION}:{CONNECTION_OF.get(first, first)}"
        if self._tested.title(connection) and not self._tested.checks(connection)["works"]:
            marks.append(f"WIP connection {self._tested.title(connection)}")
        return ", ".join(marks + open_checks)
