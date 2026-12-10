from typing import Any

from streamer_toolbox.connections.vtube_studio.boxes.vts_expression_box import Request, VtsExpressionBox


class GetActiveExpressions(VtsExpressionBox):
    """His 12-07 (save / load a model state from chat): the model's toggles (outfit, arm, wings, ...) are its
    expressions."""

    name = "get_expressions"
    label = "Get active expressions"
    help = "Which expressions (.exp3.json) of the loaded model are on now, as a list; 'all' = every one it has"
    group = "Expressions"
    outputs = {"expressions": "list", "all": "list"}

    def __init__(self, request: Request) -> None:
        super().__init__(request)

    async def run(self) -> dict[str, Any]:
        states = (await self._request("ExpressionStateRequest", {"details": False})).get("expressions", [])
        return {"expressions": [e["file"] for e in states if e.get("active")], "all": [e["file"] for e in states]}
