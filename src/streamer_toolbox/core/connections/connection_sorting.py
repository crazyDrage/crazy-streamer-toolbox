from collections.abc import Callable, Sequence

from streamer_toolbox.core.connections.connection_kinds import KIND_TITLES, OTHER, kind_title
from streamer_toolbox.core.connections.connection_state import ConnectionState
from streamer_toolbox.core.interfaces.connection import Connection

BY_NAME = "name"
BY_TYPE = "type"
BY_STATE = "connected"
SORTS = {BY_NAME: "Name", BY_TYPE: "Type", BY_STATE: "Connected"}  # his 12-11, in his order
STATE_GROUPS = ((ConnectionState.CONNECTED, "Connected"), (ConnectionState.CONNECTING, "Connecting"),
                (ConnectionState.ERROR, "Not connected"), (ConnectionState.OFF, "Off"))


def sorted_groups(connections: Sequence[Connection], by: str,
                  state: Callable[[Connection], ConnectionState] = lambda c: c.status.state) \
        -> list[tuple[str, str, list[Connection]]]:
    """Connections → overview's groups (his 12-11: "name; type (with seperator and name); connected (with
    seperator and name)"): (group key, group title, its connections by name). By name: one group without a
    title. By type: Connection.kind in KIND_TITLES' order, a plugin's own kinds after them, Other last. By
    connected: connected, connecting, not connected, off. Empty groups are left out."""
    by_name = sorted(connections, key=lambda c: (c.title.casefold(), c.id))
    if by == BY_TYPE:
        kinds = {_kind(c) for c in by_name}
        order = [k for k in KIND_TITLES if k in kinds] + sorted(kinds - set(KIND_TITLES) - {OTHER}) \
            + ([OTHER] if OTHER in kinds else [])
        return [(kind, kind_title(kind), [c for c in by_name if _kind(c) == kind]) for kind in order]
    if by == BY_STATE:
        groups = [(s.value, title, [c for c in by_name if state(c) == s]) for s, title in STATE_GROUPS]
        return [group for group in groups if group[2]]
    return [("", "", by_name)]


def sorted_connections(connections: Sequence[Connection], by: str,
                       state: Callable[[Connection], ConnectionState] = lambda c: c.status.state) -> list[Connection]:
    """The same order as one list (the side menu)."""
    return [c for _, _, group in sorted_groups(connections, by, state) for c in group]


def _kind(connection: Connection) -> str:
    return str(getattr(connection, "kind", "") or OTHER)
