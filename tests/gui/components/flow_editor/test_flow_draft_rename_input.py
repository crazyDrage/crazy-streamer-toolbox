import unittest

from streamer_toolbox.gui.components.flow_editor.flow_draft import FlowDraft
from streamer_toolbox.gui.components.flow_editor.node_draft import NodeDraft


class TestFlowDraftRenameInput(unittest.TestCase):
    """His 12-08: "I just renamed a value in the input box, doing that made all connections lose the wire"."""

    def test_every_use_follows_the_new_name(self) -> None:
        draft = FlowDraft("f", "F")
        draft.nodes = [NodeDraft("n1", "obs.text", {"text": "${box.input.video}", "file": "${box.input.video.path}",
                                                    "line": "plays ${input.video} now", "other": "${box.input.videos}",
                                                    "lines": {"a": "${input.video}"}, "count": 3})]
        draft.rename_input("video", "clip")
        self.assertEqual({"text": "${box.input.clip}", "file": "${box.input.clip.path}",
                          "line": "plays ${input.clip} now", "other": "${box.input.videos}",
                          "lines": {"a": "${input.clip}"}, "count": 3}, draft.nodes[0].params)

    def test_an_other_box_with_the_same_field_stays(self) -> None:
        draft = FlowDraft("f", "F")
        draft.nodes = [NodeDraft("n1", "obs.text", {"text": "${box.n2.video}"})]
        draft.rename_input("video", "clip")
        self.assertEqual({"text": "${box.n2.video}"}, draft.nodes[0].params)


if __name__ == "__main__":
    unittest.main()
