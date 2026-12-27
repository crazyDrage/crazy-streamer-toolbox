from ipaddress import IPv4Interface, IPv4Network

import ifaddr

SMALLEST_PREFIX = 22  # up to 1022 addresses are asked; of a bigger network only the 254 around this PC's own


def own_networks() -> list[IPv4Network]:
    """The private networks this PC is in (home network, Wi-Fi, also a virtual one of WSL or a VPN)."""
    return pick_networks((str(ip.ip), ip.network_prefix) for adapter in ifaddr.get_adapters()
                         for ip in adapter.ips if ip.is_IPv4)


def pick_networks(addresses) -> list[IPv4Network]:
    """From (address, prefix) pairs: never the internet, this PC itself or an address without a network."""
    found = []
    for address, prefix in addresses:
        own = IPv4Interface(f"{address}/{prefix}")
        if not own.is_private or own.is_loopback or own.is_link_local or prefix > 30:
            continue
        found.append(own.network if prefix >= SMALLEST_PREFIX else IPv4Interface(f"{address}/24").network)
    return list(dict.fromkeys(found))
