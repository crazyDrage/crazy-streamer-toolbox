"""What sort of thing a connection talks to (Connection.kind): the groups of Connections → sort by Type (his
12-11), in this order. A plugin may use one of these or a word of its own (its group comes after these, titled from
the word); OTHER is last."""

PLATFORM = "platform"
STREAMING_SOFTWARE = "streaming_software"
STREAM_TOOL = "stream_tool"
TIPS = "tips"
AVATAR = "avatar"
SOUND = "sound"
HEART_RATE = "heart_rate"
MESSAGES = "messages"
DEVICE = "device"
OTHER = "other"

KIND_TITLES = {
    PLATFORM: "Streaming platforms",
    STREAMING_SOFTWARE: "Streaming software",
    STREAM_TOOL: "Stream tools and bots",
    TIPS: "Tips and donations",
    AVATAR: "Avatars",
    SOUND: "Sound and voice",
    HEART_RATE: "Heart rate",
    MESSAGES: "Messages",
    DEVICE: "Devices",
}


def kind_title(kind: str) -> str:
    """A kind's group title: a known one's, else made from the word ("smart_home" → "Smart home")."""
    if kind in KIND_TITLES:
        return KIND_TITLES[kind]
    return "Other" if not kind or kind == OTHER else kind.replace("_", " ").strip().capitalize()
