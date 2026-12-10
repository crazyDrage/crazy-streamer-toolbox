class HeartRatePacket:
    """Reads a Bluetooth Heart Rate Measurement (characteristic 0x2A37, the standard every chest strap and most
    watches send). Byte 0 is flags: bit 0 = the heart rate is 2 bytes (else 1); bit 2 = the strap can tell skin
    contact, bit 1 = it has it. From the script stream-stuff wrote for his Coospo H808S (2026-12-02)."""

    @staticmethod
    def read(data: bytes) -> tuple[int, bool | None]:
        """(bpm, skin contact: True / False, None when the strap can't tell). ValueError: not a measurement."""
        if len(data) < 2 or (data[0] & 0x01 and len(data) < 3):
            raise ValueError(f"not a heart rate measurement: {bytes(data).hex()}")
        flags = data[0]
        bpm = int.from_bytes(data[1:3], "little") if flags & 0x01 else data[1]
        contact = bool(flags & 0x02) if flags & 0x04 else None
        return bpm, contact
