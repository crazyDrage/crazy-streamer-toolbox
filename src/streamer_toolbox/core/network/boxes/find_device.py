import logging
from collections.abc import AsyncIterator, Callable
from dataclasses import replace
from ipaddress import IPv4Address
from typing import Any

from streamer_toolbox.core.data.box_value import to_bool
from streamer_toolbox.core.flows.current_box import current_box
from streamer_toolbox.core.flows.flow_node import FlowNode
from streamer_toolbox.core.interfaces.box import Box
from streamer_toolbox.core.network.mac_address import clean_mac
from streamer_toolbox.core.network.network_finder import NetworkFinder

FOUND, NOT_FOUND = "found", "not_found"
ChangeBox = Callable[[str, str, Callable[[FlowNode], FlowNode]], bool]  # FlowLibrary.change_box
log = logging.getLogger(__name__)


class FindDevice(Box):
    """His 12-21: "can we find a IP device in the network with a MAC adress?", then "a box that will save the IP and
    MAC of an device. It should have a button to set MAC/IP". The router gives a device another address now and
    then; its MAC stays."""

    name = "find_device"
    label = "Find device"
    help = "Keeps a device of your home network (a plug, lamp, board, ...) and gives the IP address it has right now, " \
           "also after the router gave it another one. Goes on through 'not_found' when it is off, asleep or in " \
           "another network"
    group = "Devices"
    ports = (FOUND, NOT_FOUND)
    outputs = {"ip": "text", "mac": "text"}
    flow_only = True
    editors = {"device": "network_device"}
    labels = {"device": "Device", "mac": "MAC address", "ip": "IP address", "save_ip": "Save a new IP address",
              "seconds": "Longest search (seconds)"}
    hints = {"mac": "The device is found by this one. Empty: whoever has the IP address below, and its MAC is given",
             "ip": "Where it was when you chose it. Only when the device isn't there any more, the whole network is "
                   "searched",
             "save_ip": "On: when the device is found at another IP address, the box's IP address is changed to it in the "
                        "saved flow. Nothing else changes. Off: the box keeps the one it has",
             "seconds": "Then it goes on through not_found. It never waits longer than it needs, so leave it at 10: a "
                        "device can take 2 to answer, and a new IP address is only searched for after that"}

    def __init__(self, finder: NetworkFinder, change_box: ChangeBox | None = None) -> None:
        self._finder = finder
        self._change_box = change_box
        self.fills = {"device": self._addresses}

    @staticmethod
    def _addresses(device: Any) -> dict[str, Any]:
        """A chosen device fills in the two fields below it."""
        return {key: device.get(key, "") for key in ("mac", "ip")} if isinstance(device, dict) else {}

    def _save(self, mac: str, old: str, new: str) -> None:
        """The new address into this box of the saved flow. Not on a Test box (no flow), when the flow in the editor
        isn't saved like this, or when the address comes from a wire or a variable."""
        box = current_box.get()
        if box is None or self._change_box is None:
            return

        def change(node: FlowNode) -> FlowNode:
            params = node.params
            if node.action != f"network.{self.name}" or str(params.get("ip") or "").strip() != old \
                    or not _same(params.get("mac"), mac):
                return node
            device = params.get("device")
            if isinstance(device, dict) and _same(device.get("mac"), mac):  # the chosen device's own note of it
                params = {**params, "device": {**device, "ip": new}}
            return replace(node, params={**params, "ip": new})

        try:
            if self._change_box(*box, change):
                log.info("flow %s, box %s: its device has a new IP address, saved", *box)
        except OSError as e:  # the device was found all the same
            log.warning("flow %s, box %s: the new IP address could not be saved: %s", *box, e)

    async def run(self, device: Any = "", mac: str = "", ip: str = "", save_ip: bool = False,
                  seconds: float = 10.0) -> AsyncIterator[tuple[str, dict[str, Any]]]:
        mac, ip = str(mac or "").strip(), str(ip or "").strip()
        try:
            IPv4Address(ip or "0.0.0.0")
        except ValueError:
            raise ValueError(f"{ip!r} is not an IP address: only the numbers, e.g. 192.168.0.20") from None
        if mac:
            mac = clean_mac(mac)
            saved, ip = ip, await self._finder.find(mac, ip, float(seconds))
            if ip and ip != saved and to_bool(save_ip):
                self._save(mac, saved, ip)
        elif ip:
            mac = await self._finder.mac_of(ip)
        else:
            raise ValueError("no device chosen yet: press Choose device in the box, or type its MAC address")
        there = bool(mac and ip)

        async def go() -> AsyncIterator[tuple[str, dict[str, Any]]]:
            yield (FOUND if there else NOT_FOUND), {"ip": ip if there else "", "mac": mac}

        return go()


def _same(saved: Any, mac: str) -> bool:
    try:
        return clean_mac(saved) == mac
    except ValueError:  # empty, a wire, a variable
        return False
