import math
from dataclasses import dataclass

DAY_POINTS = 10_000  # what one Google project may spend a day (it starts again at midnight, Pacific time)
CHAT_ASK = 5  # liveChatMessages.list
LOOK = 1  # liveBroadcasts.list: is he live?
SUBSCRIBERS = 1  # subscriptions.list
SEND = 50  # liveChatMessages.insert: one chat message sent
LOOK_SECONDS = 60.0  # while he isn't live, every listening account looks for a stream this often
FASTEST = 3.0  # seconds between two asks of the chat, never faster
DAY_SECONDS = 24 * 3600


@dataclass(frozen=True)
class QuotaDay:
    """One day of YouTube requests as the Request calculator shows them, in quota points. All accounts that
    listen share the same Google project, so its 10 000 a day. The most it can use: YouTube may tell the
    toolbox to ask the chat more slowly than set."""

    looking: int  # not live: looking for a stream
    chat: int  # live: asking the chat
    subscribers: int  # the subscriber check, all day
    sending: int  # chat messages sent

    @property
    def total(self) -> int:
        return self.looking + self.chat + self.subscribers + self.sending

    @property
    def fits(self) -> bool:
        return self.total <= DAY_POINTS


def quota_day(live_hours: float, chat_seconds: float, subscriber_seconds: float, accounts: int = 1,
              sent: int = 0) -> QuotaDay:
    """The points a day costs: live_hours of stream, the chat asked every chat_seconds (not faster than
    FASTEST), new subscribers checked every subscriber_seconds (0 = off), `accounts` listening, `sent` chat
    messages written."""
    live = min(max(live_hours, 0.0), 24.0) * 3600
    accounts = max(accounts, 1)
    looking = math.ceil((DAY_SECONDS - live) / LOOK_SECONDS) * LOOK * accounts
    chat = math.ceil(live / max(chat_seconds, FASTEST)) * CHAT_ASK * accounts
    subscribers = math.ceil(DAY_SECONDS / subscriber_seconds) * SUBSCRIBERS * accounts if subscriber_seconds > 0 \
        else 0
    return QuotaDay(looking, chat, subscribers, max(sent, 0) * SEND)


def fastest_chat(live_hours: float, subscriber_seconds: float, accounts: int = 1, sent: int = 0) -> float | None:
    """The fewest whole seconds between chat asks that still fit the day; None when even the rest is too much
    (or nothing is live: any speed fits, FASTEST is given)."""
    rest = quota_day(live_hours, FASTEST, subscriber_seconds, accounts, sent)
    left = DAY_POINTS - rest.looking - rest.subscribers - rest.sending
    if live_hours <= 0:
        return FASTEST if left >= 0 else None
    if left <= 0:
        return None
    seconds = max(math.ceil(min(live_hours, 24.0) * 3600 * CHAT_ASK * max(accounts, 1) / left), FASTEST)
    while not quota_day(live_hours, seconds, subscriber_seconds, accounts, sent).fits:  # rounding up per ask
        seconds += 1
    return float(seconds)
