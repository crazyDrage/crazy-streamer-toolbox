import re
import subprocess
import time

from streamer_toolbox.core.network.mac_address import MAC, clean_mac
from streamer_toolbox.core.network.neighbor_table import NeighborTable
from streamer_toolbox.core.network.wake import wake

LINE = re.compile(rf"^(\d+\.\d+\.\d+\.\d+) .*?lladdr ({MAC.pattern}).* (\w+)$", re.MULTILINE)
SURE = {"REACHABLE", "PERMANENT"}  # it answered just now
LONGEST = 9.0  # seconds: the system asks an address it knew again after 5 s, three times, before it gives up


class LinuxNeighbors(NeighborTable):
    """Linux: `ip neigh`. It has no call to ask an address again, so a tiny packet makes the system check it."""

    def known(self) -> dict[str, str]:
        return {ip: mac for ip, (mac, _) in self.parse(self._shown()).items()}

    @staticmethod
    def parse(text: str) -> dict[str, tuple[str, str]]:
        """{ip: (mac, state)}; an address nobody has (FAILED, INCOMPLETE) has no MAC and is left out."""
        return {ip: (clean_mac(mac), state) for ip, mac, state in LINE.findall(text)}

    def ask(self, ip: str) -> str:
        wake([ip])
        end = time.monotonic() + LONGEST
        while time.monotonic() < end:
            time.sleep(0.25)
            mac, state = self.parse(self._shown(ip)).get(ip, ("", "FAILED"))
            if state in SURE:
                return mac
            if state == "FAILED" and end - time.monotonic() < LONGEST - 3.5:
                return ""
        return ""

    def who_has(self, mac: str, ips: list[str], seconds: float) -> str:
        if not ips:
            return ""
        wake(ips)
        wanted, end = set(ips), time.monotonic() + min(seconds, LONGEST)
        while time.monotonic() < end:
            for ip, (found, state) in self.parse(self._shown()).items():
                if found == mac and state in SURE and ip in wanted:
                    return ip
            time.sleep(0.1)
        return ""

    @staticmethod
    def _shown(ip: str = "") -> str:
        command = ["ip", "-4", "neigh", "show", *([ip] if ip else [])]
        return subprocess.run(command, capture_output=True, text=True, timeout=10).stdout
