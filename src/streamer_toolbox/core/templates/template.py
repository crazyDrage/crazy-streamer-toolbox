from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from streamer_toolbox.core.exports.export_part import KINDS


@dataclass(frozen=True)
class Template:
    """One template on the Templates page (his round 98): a finished export with a title and a description, to
    import with one button. `shipped`: it comes with the toolbox (core/templates/shipped); otherwise it is one
    of his own (the settings folder's templates/), which he can delete."""

    id: str
    title: str
    description: str
    shipped: bool
    path: Path
    kinds: dict[str, int] = field(default_factory=dict)  # kind → how many of it are inside

    @property
    def inside(self) -> str:
        """ "2 flows, 1 Live page, 5 Live buttons" """
        return ", ".join(f"{count} {_plural(KINDS.get(kind, kind), count)}" for kind, count in self.kinds.items())

    @staticmethod
    def count(kinds: list[str]) -> dict[str, int]:
        counted = Counter(kinds)
        return {kind: counted[kind] for kind in KINDS if kind in counted}


def _plural(word: str, count: int) -> str:
    """ "Flow" → "flows", "Live page" → "Live pages" (Live is a name)."""
    word = word if word.startswith("Live") else word.lower()
    return word if count == 1 else word + "s"
