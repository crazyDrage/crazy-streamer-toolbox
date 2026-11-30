from urllib.parse import urlsplit, urlunsplit


def ipv4_local(url: str) -> str:
    """The address with "localhost" as 127.0.0.1, any other address as it is. Windows tries localhost's IPv6 address
    first and waits 2 s for the refusal; a program that listens on IPv4 only (Warudo) then costs 2 s per message
    (measured 11-23: 2048 ms against 2 ms; his "it looks like the connection take a while")."""
    parts = urlsplit(url)
    if parts.hostname != "localhost":
        return url
    return urlunsplit(parts._replace(netloc=f"127.0.0.1:{parts.port}" if parts.port else "127.0.0.1"))
