from abc import ABC, abstractmethod


class NeighborTable(ABC):
    """The system's list of who is in the home network (ARP): which IP address belongs to which MAC. Every call
    blocks; NetworkFinder runs them in threads. No admin rights needed."""

    @abstractmethod
    def known(self) -> dict[str, str]:
        """{ip: mac} as the system remembers it. May be out of date: a device that left or got a new address."""

    @abstractmethod
    def ask(self, ip: str) -> str:
        """Asks the network who has this address right now: its MAC, "" when nobody answers (takes seconds)."""

    @abstractmethod
    def who_has(self, mac: str, ips: list[str], seconds: float) -> str:
        """Asks all these addresses at once and gives the first one that has this MAC, as soon as it answers;
        "" when none does, or not within `seconds`."""
