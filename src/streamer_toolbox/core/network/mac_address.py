import re

GROUP = r"[0-9a-fA-F]{2}"
MAC = re.compile(rf"(?:{GROUP}[:-]){{5}}{GROUP}")  # as arp and ip print it


def clean_mac(text: str) -> str:
    """A MAC address however it is written (AA-BB-.., aa:bb:.., aabb.ccdd.eeff, AABBCC...) as aa:bb:cc:dd:ee:ff."""
    digits = re.sub(r"[\s:.\-]", "", str(text)).lower()
    if not re.fullmatch(r"[0-9a-f]{12}", digits):
        raise ValueError(f"{str(text).strip()!r} is not a MAC address: it has 12 digits (0-9, A-F), "
                         "e.g. AA:BB:CC:DD:EE:FF")
    return ":".join(digits[i:i + 2] for i in range(0, 12, 2))


def one_device(mac: str) -> bool:
    """False for the addresses that mean many devices (broadcast, multicast) or none (all zeros)."""
    return not int(mac[:2], 16) & 1 and mac != "00:00:00:00:00:00"
