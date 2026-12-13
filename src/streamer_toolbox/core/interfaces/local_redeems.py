from abc import ABC, abstractmethod

from streamer_toolbox.connections.twitch.local_redeem import LocalRedeem


class LocalRedeems(ABC):
    """The toolbox's own redeem list, for the Redeems tab and the boxes (his 12-11): any number of redeems, of
    which at most Twitch's limit are on Twitch. Taking one off deletes it on Twitch (redeems still waiting get
    their points back); putting it on makes it there again. Flows keep a redeem's own id, so they stay
    connected through both."""

    limit: int  # Twitch's most rewards per channel

    @abstractmethod
    def all(self) -> list[LocalRedeem]:
        """Every redeem as the list has it now (no call to Twitch)."""

    @abstractmethod
    def groups(self) -> list[str]:
        """The group names in use, A-Z."""

    @abstractmethod
    async def refresh(self) -> list[LocalRedeem]:
        """Reads Twitch and takes in what changed there; gives every redeem. Raises when Twitch can't be read."""

    @abstractmethod
    async def used(self) -> int:
        """How many rewards are on Twitch now (the dashboard's count too)."""

    @abstractmethod
    async def put_on(self, redeem_ids: list[str]) -> None:
        """Makes them on Twitch (those already there stay). TwitchFull when they don't all fit: then none is
        made."""

    @abstractmethod
    async def take_off(self, redeem_ids: list[str]) -> None:
        """Deletes them on Twitch; they stay in the list. PermissionError for a dashboard reward (Twitch's rule):
        then none is taken off."""

    @abstractmethod
    async def waiting(self, redeem_ids: list[str]) -> int:
        """How many redeems of these wait in their queues on Twitch (a refund if they're taken off). Those not on
        Twitch, made on the dashboard or skipping the queue have none to count."""

    @abstractmethod
    async def save(self, redeem: LocalRedeem, on_twitch: bool) -> LocalRedeem:
        """A new or changed redeem: changed on Twitch too when it's there, made there when on_twitch and it isn't
        yet. Gives it as kept."""

    @abstractmethod
    async def forget(self, redeem_id: str) -> None:
        """Takes it off Twitch (if it's there) and out of the list."""
