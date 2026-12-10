from contextvars import ContextVar

# What started a flow at its Manual Start box (his 12-09: "I need a variable on `Start · Manual` - where it came
# from? (test, button, API, ...) - ID"): the Start box's dots `from` and `id`. His 12-09: "should be called `id`,
# because it can be different for every type": a Live button's ID now; empty for the others (for now)
FROM, ID = "from", "id"
# the values of `from`; FROM_FLOW: another flow ran it as a box, FROM_TOOLBOX: anything else (the Flows page's Run)
FROM_BUTTON, FROM_TEST, FROM_API, FROM_MCP, FROM_FLOW, FROM_TOOLBOX = "button", "test", "api", "mcp", "flow", "toolbox"

# (from, button ID) set by what runs an action from outside a flow: a Live button press, the API, the MCP server
started_by: ContextVar[tuple[str, str]] = ContextVar("started_by", default=(FROM_TOOLBOX, ""))
