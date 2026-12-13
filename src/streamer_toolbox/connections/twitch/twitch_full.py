class TwitchFull(Exception):
    """Twitch takes at most `limit` rewards per channel: putting `wanted` more on doesn't fit while `used` are on
    there. The Redeems tab answers it with its Make room window; a flow box fails with the message."""

    def __init__(self, wanted: int, used: int, limit: int) -> None:
        self.wanted = wanted
        self.used = used
        self.limit = limit
        free = max(0, limit - used)
        super().__init__(f"{used} of {limit} rewards are on Twitch, {wanted} more don't fit: take "
                         f"{wanted - free} off Twitch first")
