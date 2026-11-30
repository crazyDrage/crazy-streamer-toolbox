from pathlib import Path

from streamer_toolbox.devtools.package.packager import Packager

TRACKED = ["src/streamer_toolbox/__main__.py", "plugins/hello/main.py", "config/toolbox.example.toml",
           "config/static/.gitkeep",
           "requirements.txt", "docs/USER_GUIDE.md", "docs/WIDGETS.md", "docs/HANDOFF.md", "CLAUDE.md",
           "docs/ai/rules.md", "docs/manual/index.md",
           "tests/test_x.py", "start.bat"]


class ListedPackager(Packager):
    """A Packager that is told what git tracks."""

    def tracked(self) -> list[str]:
        return TRACKED

    def _licences(self, folder: Path) -> None:
        """No real libraries in these builds: LicenceList has its own tests."""
