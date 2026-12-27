import ctypes
import re
import socket
import struct
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from streamer_toolbox.core.network.mac_address import MAC, clean_mac
from streamer_toolbox.core.network.neighbor_table import NeighborTable

LINE = re.compile(rf"(\d+\.\d+\.\d+\.\d+)\s+({MAC.pattern})")  # the words around it are in Windows' language
NO_WINDOW = 0x08000000
AT_ONCE = 256  # addresses asked side by side; one nobody has takes 4 s


class WindowsNeighbors(NeighborTable):
    """Windows: `arp -a`, and SendARP, which asks the network again whatever the list says."""

    def known(self) -> dict[str, str]:
        shown = subprocess.run(["arp", "-a"], capture_output=True, timeout=10, creationflags=NO_WINDOW)
        return self.parse(shown.stdout.decode("ascii", "replace"))

    @staticmethod
    def parse(text: str) -> dict[str, str]:
        return {ip: clean_mac(mac) for ip, mac in LINE.findall(text)}

    def ask(self, ip: str) -> str:
        found, size = (ctypes.c_ubyte * 8)(), ctypes.c_ulong(8)
        address = struct.unpack("<I", socket.inet_aton(ip))[0]
        failed = ctypes.windll.iphlpapi.SendARP(address, 0, found, ctypes.byref(size))
        return "" if failed or size.value != 6 else clean_mac(bytes(found[:6]).hex())

    def who_has(self, mac: str, ips: list[str], seconds: float) -> str:
        if not ips or seconds <= 0:
            return ""
        pool = ThreadPoolExecutor(min(AT_ONCE, len(ips)), thread_name_prefix="network")
        end = time.monotonic() + seconds
        try:
            asked = {pool.submit(self.ask, ip): ip for ip in ips}
            for job in as_completed(asked, timeout=max(0.0, end - time.monotonic())):
                if job.result() == mac:
                    return asked[job]
        except TimeoutError:
            pass
        finally:
            pool.shutdown(wait=False, cancel_futures=True)  # those still asking end by themselves
        return ""
