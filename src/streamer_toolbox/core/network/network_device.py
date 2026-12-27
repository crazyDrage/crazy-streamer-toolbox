from dataclasses import dataclass


@dataclass(frozen=True)
class NetworkDevice:
    """A device in the home network that answered: its address now, its MAC (aa:bb:..) and its name, if the
    network knows one."""

    ip: str
    mac: str
    name: str = ""
