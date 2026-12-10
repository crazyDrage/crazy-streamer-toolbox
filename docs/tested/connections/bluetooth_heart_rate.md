# Connections > Heart rate (Bluetooth)

| What | Name in the code | AI checked | Works | Understandable | Usable | Last change | Note |
|---|---|---|---|---|---|---|---|
| Heart rate (Bluetooth) | `bluetooth_heart_rate` | 2026-12-02 | - | - | - | 2026-12-02 | From stream-stuff's heart_rate_test.py for his Coospo H808S (handed over 12-02). bleak: Heart Rate Service 0x180D, name contains the tab's text, Measurement 0x2A37 → the heart rate (trigger Heart rate changed, Get heart rate); no skin contact: left out; taken off: looks again every 5 s. Tried with a fake strap and made-up packets only; never with the real strap. A Bluetooth scan on this PC: not run |
