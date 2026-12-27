import socket
from collections.abc import Iterable

DISCARD = 9  # the port whose packets are thrown away


def wake(addresses: Iterable[str]) -> None:
    """One empty packet to each address. The system has to find out who has the address to send it, so a device
    lands in its list, also one that doesn't answer a ping. Nothing is read back."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
        for address in addresses:
            try:
                sender.sendto(b"", (address, DISCARD))
            except OSError:  # no way to this address: the others still get theirs
                continue
