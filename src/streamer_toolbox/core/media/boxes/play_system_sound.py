from typing import TYPE_CHECKING

from streamer_toolbox.core.interfaces.box import Box

if TYPE_CHECKING:
    from streamer_toolbox.core.media.sound_actions import SoundActions

# the names Control Panel → Sound → Sounds shows → Windows' event names (his 12-13: "an alert sound of the OS")
SYSTEM_SOUNDS = {
    "Default Beep": ".Default",
    "Notification": "Notification.Default",
    "Asterisk": "SystemAsterisk",
    "Exclamation": "SystemExclamation",
    "Critical Stop": "SystemHand",
    "Question": "SystemQuestion",
    "System Notification": "SystemNotification",
    "New Mail Notification": "Notification.Mail",
    "Instant Message Notification": "Notification.IM",
    "New Text Message Notification": "Notification.SMS",
    "Calendar Reminder": "Notification.Reminder",
    "Message Nudge": "MessageNudge",
    "Device Connect": "DeviceConnect",
    "Device Disconnect": "DeviceDisconnect",
    "Device Failed to Connect": "DeviceFail",
    "Low Battery Alarm": "LowBatteryAlarm",
    "Critical Battery Alarm": "CriticalBatteryAlarm",
    "Windows User Account Control": "WindowsUAC",
}


class PlaySystemSound(Box):
    name = "system"
    label = "Play system sound"
    help = "Plays one of Windows' own sounds (Exclamation, Critical Stop, Notification, ...): the file set for it " \
           "in Windows' sound settings, on the toolbox's sound output like Play sound. Wait = the flow goes on " \
           "when the sound ended"
    group = "Play"
    hints = {"sound": "a sound of Control Panel → Sound → Sounds, or Windows' own event name (e.g. MailBeep)",
             "volume": "0 to 1"}

    def __init__(self, sound: "SoundActions") -> None:
        self._sound = sound
        self.options = {"sound": self._names}

    async def run(self, sound: str = "Default Beep", volume: float = 1.0, wait: bool = False) -> float:
        return await self._sound.play_system(sound, volume, wait)

    @staticmethod
    async def _names() -> list[str]:
        return list(SYSTEM_SOUNDS)
