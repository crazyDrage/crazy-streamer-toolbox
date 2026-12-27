import asyncio
import socket
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from ipaddress import IPv4Address, IPv4Network

from streamer_toolbox.core.network.linux_neighbors import LinuxNeighbors
from streamer_toolbox.core.network.mac_address import clean_mac, one_device
from streamer_toolbox.core.network.neighbor_table import NeighborTable
from streamer_toolbox.core.network.network_device import NetworkDevice
from streamer_toolbox.core.network.own_networks import own_networks
from streamer_toolbox.core.network.wake import wake
from streamer_toolbox.core.network.windows_neighbors import WindowsNeighbors

ANSWERS = 2.5  # seconds devices get to answer (tried 12-21: all within 2)
AT_KNOWN = 2.5  # seconds a device gets to answer where it was, before everyone is asked (slowest seen: 2.2)
SEARCH_AGAIN = 60.0  # seconds before the whole network is searched again for a device that wasn't there
NAMES = 3.0  # seconds for the names; one the network doesn't know can take 5


def host_name(ip: str) -> str:
    try:
        return socket.gethostbyaddr(ip)[0]
    except OSError:
        return ""


class NetworkFinder:
    """Finds the devices in the home network without the router (his 12-21: "if someone can't access the router or
    doesn't have the knowledge for it, we need to have something to find devices"). Only when asked: every
    address of this PC's own networks gets one empty packet, then the system's list says who is there. What it
    says is asked again, because it also remembers devices that left or changed their address."""

    def __init__(self, table: NeighborTable | None = None,
                 networks: Callable[[], list[IPv4Network]] = own_networks,
                 waker: Callable[[list[str]], None] = wake, namer: Callable[[str], str] = host_name,
                 answers: float = ANSWERS, names: float = NAMES) -> None:
        self._table = table or (WindowsNeighbors() if sys.platform == "win32" else LinuxNeighbors())
        self._networks = networks
        self._wake = waker
        self._namer = namer
        self._answers = answers
        self._names = names
        self._found: dict[str, str] = {}  # mac → where it was found last
        self._gone: dict[str, float] = {}  # mac → until when the whole network isn't searched for it again

    async def devices(self) -> list[NetworkDevice]:
        """Everyone who answers now, by address, with names."""
        known = await self._search()
        there, names = await asyncio.gather(self._there(known), self._named(list(known)))
        return [NetworkDevice(ip, mac, names.get(ip, "")) for ip, mac in
                sorted(there.items(), key=lambda pair: IPv4Address(pair[0]))]

    async def find(self, mac: str, ip: str = "", seconds: float = 10.0) -> str:
        """The address a device has now, "" when it doesn't answer within `seconds`. ip: where it was last. Only the
        addresses it is known by are asked. The whole network only when it isn't at one of them (his 12-21: "it
        should only look for the new IP if the old one doesn't fit. I try to avoid doing a broadcast at every
        request"), and not again for a while when it wasn't there either."""
        wanted = clean_mac(mac)
        loop = asyncio.get_running_loop()
        end = loop.time() + float(seconds)
        known = [self._found.get(wanted, ""), ip, *(i for i, m in (await self._known()).items() if m == wanted)]
        rounds = [(list(dict.fromkeys(filter(None, known))), AT_KNOWN)]
        if loop.time() >= self._gone.get(wanted, 0.0):
            rounds += [(self._hosts(ip), seconds)] * 2  # a device that is there misses a question now and then
        searched = 0.0  # seconds the whole network had to answer
        for number, (ips, longest) in enumerate(rounds):
            left = min(longest, end - loop.time())
            searched += max(left, 0.0) if number else 0.0
            if ips and left > 0 and (found := await asyncio.to_thread(self._table.who_has, wanted, ips, left)):
                self._found[wanted] = found
                self._gone.pop(wanted, None)
                return found
        if searched >= AT_KNOWN:  # with a short `seconds` it had no real chance: search again next time
            self._gone[wanted] = loop.time() + SEARCH_AGAIN
        return ""

    async def mac_of(self, ip: str) -> str:
        """The MAC of who has this address now, "" when nobody answers."""
        return await asyncio.to_thread(self._ask, ip)

    def _ask(self, ip: str) -> str:
        return self._table.ask(ip) or self._table.ask(ip)  # a dozing device misses a question now and then

    def _hosts(self, near: str = "") -> list[str]:
        """Every address of the network that `near` is in; of all this PC's networks without one (one may be a
        virtual one, of WSL or a VPN)."""
        networks = self._networks()
        if near:
            networks = [n for n in networks if IPv4Address(near) in n] or networks
        return [str(host) for network in networks for host in network.hosts()]

    async def _search(self) -> dict[str, str]:
        await asyncio.to_thread(self._wake, self._hosts())
        await asyncio.sleep(self._answers)
        return await self._known()

    async def _known(self) -> dict[str, str]:
        networks = self._networks()
        return {ip: mac for ip, mac in (await asyncio.to_thread(self._table.known)).items()
                if one_device(mac) and any(IPv4Address(ip) in network for network in networks)}

    async def _there(self, known: dict[str, str]) -> dict[str, str]:
        found = await self._each(self._ask, list(known), None)
        return {ip: mac for ip, mac in found.items() if mac and mac == known[ip]}

    async def _named(self, ips: list[str]) -> dict[str, str]:
        return await self._each(self._namer, ips, self._names)

    @staticmethod
    async def _each(ask: Callable[[str], str], ips: list[str], longest: float | None) -> dict[str, str]:
        """ask for every address side by side; those not done after `longest` seconds are left out."""
        if not ips:
            return {}
        pool = ThreadPoolExecutor(min(64, len(ips)), thread_name_prefix="network")
        loop = asyncio.get_running_loop()
        asked = {loop.run_in_executor(pool, ask, ip): ip for ip in ips}
        try:
            done, _ = await asyncio.wait(asked, timeout=longest)
            return {asked[job]: job.result() for job in done}
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
