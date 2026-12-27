from nicegui import ui

from streamer_toolbox.core.network.network_finder import NetworkFinder
from streamer_toolbox.gui.components.network_tool.device_list import DeviceList


class NetworkTool:
    """Network devices on the Tools page: every device in the home network with its name, address and MAC, for
    people who can't look into their router (his 12-21)."""

    def __init__(self, finder: NetworkFinder) -> None:
        self._finder = finder

    def build(self) -> None:
        with ui.card().classes("w-full gap-2"):
            ui.label("Devices in your network").classes("text-lg font-semibold")
            ui.label("Finds the IP and MAC address of what is in your home network, without the router: lamps, "
                     "boards, consoles, phones, other PCs.").classes("text-sm opacity-80")
            DeviceList(self._finder).build()
            ui.label("Not in the list? It is off or asleep, or in another network (guest Wi-Fi). Phones often use a "
                     "made-up MAC per Wi-Fi. The router may give a device another IP later; its MAC stays: the "
                     "flow box Network · Find device keeps a device and gives its IP of the moment.") \
                .classes("text-xs opacity-60")
