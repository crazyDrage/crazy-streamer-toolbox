import json

LOOPBACK_STARTS = ("http://localhost:", "http://127.0.0.1:")  # an address on this PC, with a port


def client_fields(data: bytes, redirect_url: str) -> dict[str, str]:
    """The YouTube tab's fields from the JSON Google gives for an OAuth client (Clients → the client → Download
    JSON): {"installed": {...}} for a Desktop app, {"web": {...}} for a Web application, each with client_id and
    client_secret. A Desktop app may use any address on this PC, so redirect_url stays; a Web application only
    the addresses it lists: redirect_url stays when it is one of them, else the first one on this PC with a
    port. ValueError (words for the streamer) when the file is something else."""
    try:
        found = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as e:
        raise ValueError("this is not a JSON file") from e
    client = found.get("installed") or found.get("web") if isinstance(found, dict) else None
    if not isinstance(client, dict) or not client.get("client_id") or not client.get("client_secret"):
        raise ValueError("this is not the JSON file of a Google OAuth client (it has no client_id and "
                         "client_secret)")
    fields = {"client_id": str(client["client_id"]).strip(), "client_secret": str(client["client_secret"]).strip()}
    if "web" in found:
        listed = [str(uri).rstrip("/") for uri in client.get("redirect_uris") or []]
        if redirect_url.rstrip("/") not in listed:
            usable = [uri for uri in listed if uri.startswith(LOOPBACK_STARTS)]
            if not usable:
                raise ValueError(f"this Web application client has no redirect URI on this PC: add {redirect_url} "
                                 "to it in the Google console, or make a Desktop app client instead")
            fields["redirect_url"] = usable[0]
    return fields
