from abc import ABC, abstractmethod

CLAIM_LINK = "https://fansly.com/managementsession/claim/"


class SessionClaim(ABC):
    """Turns a Fansly Management Session's claim link into the session's token (his 12-10: "fansly `Management
    Sessions` with an link to claim"). The link itself isn't the token: Fansly's own page claims the session
    when the link is opened logged out, and keeps the token in that page's storage."""

    @abstractmethod
    async def claim(self, link: str) -> str:
        """The token; raises with words the streamer understands when it can't be had."""
