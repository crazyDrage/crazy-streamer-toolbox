import logging

from streamer_toolbox.connections.fansly.session_claim import CLAIM_LINK, SessionClaim

log = logging.getLogger(__name__)


class BackupSessionClaim(SessionClaim):
    """Tries one way to claim, and when that doesn't work the other (his 12-11: "as backup, if it doesn't work,
    we open the window"): first DirectSessionClaim, then BrowserSessionClaim. A link that isn't a claim link is
    refused at once, without the backup. `last_way` says which one claimed ("direct" / "backup")."""

    def __init__(self, first: SessionClaim, backup: SessionClaim) -> None:
        self._first = first
        self._backup = backup
        self.last_way = ""

    async def claim(self, link: str) -> str:
        if not str(link).strip().startswith(CLAIM_LINK):  # the window wouldn't help either
            raise ValueError(f"That isn't a claim link: it starts with {CLAIM_LINK}")
        try:
            token = await self._first.claim(link)
            self.last_way = "direct"
            return token
        except Exception as error:  # Fansly changed its page or refused: the window still works
            log.info("Fansly: claiming without a window didn't work (%s); opening the window", error)
        token = await self._backup.claim(link)
        self.last_way = "backup"
        return token
