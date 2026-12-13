import math
import random
import re
import struct
import time

MASK = 0xFFFFFFFF


class FanslyClientCheck:
    """The check headers Fansly's own website puts on its API calls (his 12-11, "check no window": claiming a
    Management Session without a browser needs them). Read from Fansly's main.js on 2026-12-11:

        fansly-client-id    = the device id (GET /api/v1/device/id)
        fansly-client-ts    = now in ms, plus a random -5 s .. +5 s
        fansly-client-check = cyrb53(checkKey + "_" + the address's path + "_" + device id), in hex

    The key is built in the page's code and changes when Fansly wants: key_from() reads it from main.js. The
    page sets it twice, the first one a decoy; the last one counts. A shape it doesn't know raises ValueError
    (then the claim falls back to the browser window). cyrb53 is bryc's public-domain hash, written here from
    the algorithm."""

    @staticmethod
    def cyrb53(text: str, seed: int = 0) -> int:
        h1, h2 = 0xDEADBEEF ^ seed, 0x41C6CE57 ^ seed
        units = text.encode("utf-16-le")
        for code in struct.unpack(f"<{len(units) // 2}H", units):  # JS charCodeAt: UTF-16 code units
            h1, h2 = _imul(h1 ^ code, 2654435761), _imul(h2 ^ code, 1597334677)
        h1 = _imul(h1 ^ (h1 >> 16), 2246822507) ^ _imul(h2 ^ (h2 >> 13), 3266489909)
        h2 = _imul(h2 ^ (h2 >> 16), 2246822507) ^ _imul(h1 ^ (h1 >> 13), 3266489909)
        return 4294967296 * (2097151 & h2) + (h1 & MASK)

    @classmethod
    def headers(cls, key: str, path: str, device_id: str) -> dict[str, str]:
        """The three headers for one call to that path (/api/v1/..., no query)."""
        stamp = int(time.time() * 1000) + (5000 - math.floor(10000 * random.random()))
        return {"fansly-client-id": device_id, "fansly-client-ts": str(stamp),
                "fansly-client-check": format(cls.cyrb53(f"{key}_{path}_{device_id}"), "x")}

    @staticmethod
    def key_from(js: str) -> str:
        """The check key main.js ends up with."""
        start = js.find("this.checkKey_=")
        end = js.find("isValid(", start)
        if start < 0 or end < 0:
            raise ValueError("Fansly's page has no check key where it used to be")
        part = js[start:end]
        found = ""
        for match in re.finditer(r"this\.checkKey_=", part):
            found = _value(part[match.end():], part[:match.start()])
        if not found:
            raise ValueError("Fansly's check key has a shape the toolbox doesn't know yet")
        return found


def _imul(a: int, b: int) -> int:
    return ((a & MASK) * (b & MASK)) & MASK


def _value(expression: str, before: str) -> str:
    """One of the shapes seen: ["a","b"].reverse().join("-")+"-c", NAME.join("-") after NAME.push("a") calls,
    or a plain "text"."""
    shown = re.match(r'\[((?:"[^"]*",?)*)\](\.reverse\(\))?\.join\("([^"]*)"\)(?:\+"([^"]*)")?', expression)
    if shown:
        parts = re.findall(r'"([^"]*)"', shown.group(1))
        parts = parts[::-1] if shown.group(2) else parts
        return shown.group(3).join(parts) + (shown.group(4) or "")
    joined = re.match(r'(\w+)\.join\("([^"]*)"\)', expression)
    if joined:
        name = re.escape(joined.group(1))
        last_new = max((m.end() for m in re.finditer(rf"\b{name}=\[\]", before)), default=0)
        parts = re.findall(rf'\b{name}\.push\("([^"]*)"\)', before[last_new:])
        return joined.group(2).join(parts) if parts else ""
    plain = re.match(r'"([^"]*)"', expression)
    return plain.group(1) if plain else ""
