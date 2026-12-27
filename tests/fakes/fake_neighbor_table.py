from streamer_toolbox.core.network.neighbor_table import NeighborTable


class FakeNeighborTable(NeighborTable):
    """`remembered`: what the system's list says; `real`: who has which address now; `asked`: the addresses of
    every who_has. wake() is what a packet to every address does: whoever is there gets into the list."""

    def __init__(self, remembered: dict[str, str], real: dict[str, str]) -> None:
        self.remembered = dict(remembered)
        self.real = real
        self.woken: list[str] = []
        self.asked: list[list[str]] = []

    def known(self) -> dict[str, str]:
        return dict(self.remembered)

    def ask(self, ip: str) -> str:
        return self.real.get(ip, "")

    def who_has(self, mac: str, ips: list[str], seconds: float) -> str:
        self.asked.append(ips)
        return next((ip for ip in ips if self.real.get(ip) == mac), "")

    def wake(self, addresses: list[str]) -> None:
        self.woken += addresses
        self.remembered |= {ip: mac for ip, mac in self.real.items() if ip in addresses}
