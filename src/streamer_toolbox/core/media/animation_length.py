import struct
from pathlib import Path

PNG = b"\x89PNG\r\n\x1a\n"


class AnimationLength:
    """How long one pass of an animated picture takes (APNG, GIF, animated WebP), read from the file's own frame
    delays. ffmpeg (OBS's Media Source) gives no length for them (his 12-12, lurk_animation: an APNG of 5.41 s,
    ffprobe: duration N/A, and its last frame's 1.85 s are after the last frame's start). None: not an
    animation, or not a file this can read."""

    @staticmethod
    def seconds(path: Path) -> float | None:
        try:
            with path.open("rb") as file:
                data = file.read()
        except OSError:
            return None
        try:
            if data.startswith(PNG):
                return _apng(data)
            if data[:6] in (b"GIF87a", b"GIF89a"):
                return _gif(data)
            if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
                return _webp(data)
        except (struct.error, IndexError):
            return None
        return None


def _apng(data: bytes) -> float | None:
    """Each frame control chunk (fcTL) has its delay as a fraction (0 below the line = hundredths)."""
    pos, total, frames = 8, 0.0, 0
    while pos + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[pos:pos + 8])
        if kind == b"fcTL":
            numerator, denominator = struct.unpack(">HH", data[pos + 28:pos + 32])
            total += numerator / (denominator or 100)
            frames += 1
        elif kind == b"IEND":
            break
        pos += 12 + size
    return total if frames > 1 else None


def _gif(data: bytes) -> float | None:
    """The delay of each Graphic Control Extension, in hundredths; the blocks in between are skipped."""
    pos, total, frames = 13, 0.0, 0
    flags = data[10]
    if flags & 0x80:  # a global colour table
        pos += 3 * (2 << (flags & 7))
    delay = 0
    while pos < len(data):
        block = data[pos]
        if block == 0x3B:  # the end
            break
        if block == 0x21:  # an extension
            if data[pos + 1] == 0xF9:
                delay = struct.unpack("<H", data[pos + 4:pos + 6])[0]
            pos = _past_sub_blocks(data, pos + 2)
        elif block == 0x2C:  # an image: one frame
            frames += 1
            total += delay / 100 if delay > 1 else 0.1  # 0 or 1 hundredths: a tenth, as browsers play it
            delay = 0
            local = data[pos + 9]
            pos += 10
            if local & 0x80:
                pos += 3 * (2 << (local & 7))
            pos = _past_sub_blocks(data, pos + 1)  # after the LZW code size
        else:
            return None
    return total if frames > 1 else None


def _past_sub_blocks(data: bytes, pos: int) -> int:
    while data[pos]:
        pos += data[pos] + 1
    return pos + 1


def _webp(data: bytes) -> float | None:
    """Each ANMF chunk has its frame's duration in milliseconds (24 bits, after its place and size)."""
    pos, total, frames = 12, 0.0, 0
    while pos + 8 <= len(data):
        kind, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        if kind == b"ANMF":
            total += int.from_bytes(data[pos + 20:pos + 23], "little") / 1000
            frames += 1
        pos += 8 + size + (size & 1)
    return total if frames > 1 else None
