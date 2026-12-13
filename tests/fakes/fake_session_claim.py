from streamer_toolbox.connections.fansly.session_claim import CLAIM_LINK, SessionClaim


class FakeSessionClaim(SessionClaim):
    """Claims any link that looks like a claim link, without a browser: gives `token`."""

    def __init__(self, token: str = "session-token") -> None:
        self.token = token
        self.links: list[str] = []

    async def claim(self, link: str) -> str:
        self.links.append(link)
        if not link.startswith(CLAIM_LINK):
            raise ValueError("That isn't a claim link")
        return self.token
