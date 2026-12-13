import secrets

from streamer_toolbox.core.interfaces.box import Box

LONGEST = 1000


class RandomHex(Box):
    name = "random_hex"
    label = "Random hex text"
    help = "A random text of hex digits (0-9, a-f) as long as you like, e.g. 9f3a1c for a length of 6: an id, a " \
           "code. It picks once, where its run wire reaches it: every box it is wired into gets that same text"
    group = "Random"
    flow_only = True  # a run wire, like Random number: one text for every box that reads it
    hints = {"length": f"how many digits, 1 to {LONGEST}"}

    async def run(self, length: int = 6) -> str:
        wanted = int(float(length))
        if not 1 <= wanted <= LONGEST:
            raise ValueError(f"length is 1 to {LONGEST}, not {wanted}")
        return secrets.token_hex((wanted + 1) // 2)[:wanted]
