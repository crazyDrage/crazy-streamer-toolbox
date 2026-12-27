import json
import re
from dataclasses import dataclass
from pathlib import Path

ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
MAIN_PATTERN = re.compile(r"^[A-Za-z_]\w*\.py$")
CLASS_PATTERN = re.compile(r"^[A-Za-z_]\w*$")
MANIFEST = "plugin.json"


@dataclass(frozen=True)
class PluginManifest:
    """plugin.json, the info file of a drop-in plugin folder:

        plugins/<id>/
          plugin.json   {"id", "name", "version", "api_version"; optional "description", "author",
                         "main" (default "main.py"), "class" (default: the one ToolboxPlugin in main),
                         "types" (plugin_types ids, like a listing's: ["bot", "game"]),
                         "requires" (other plugins it needs: ["smart_home_base"], or with the lowest
                         version {"smart_home_base": "0.2.0"}; his 12-27)}
          main.py       the entry point: its ToolboxPlugin's register(ctx) adds everything the plugin has
          lib/          the plugin's other Python classes (main.py: from .lib.thing import Thing)
          resources/    pictures, default settings, JS, ... (ctx.resources, ctx.resource_url)
    """

    id: str
    name: str
    version: str
    api_version: int
    folder: Path
    main: str = "main.py"
    class_name: str = ""
    description: str = ""
    author: str = ""
    types: tuple[str, ...] = ()
    requires: tuple[tuple[str, str], ...] = ()  # (plugin id, lowest version or "")

    @property
    def resources(self) -> Path:
        return self.folder / "resources"

    @classmethod
    def read(cls, path: Path) -> "PluginManifest":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as e:
            raise ValueError(f"{path}: not valid JSON ({e})") from e
        if not isinstance(data, dict):
            raise ValueError(f"{path}: must be a JSON object")
        missing = [k for k in ("id", "name", "version", "api_version") if k not in data]
        if missing:
            raise ValueError(f"{path}: missing {', '.join(missing)}")
        if not isinstance(data["id"], str) or not ID_PATTERN.match(data["id"]):
            raise ValueError(f"{path}: id must be lowercase letters, digits and _ (got {data['id']!r})")
        main = data.get("main", "main.py")
        if not MAIN_PATTERN.match(str(main)):
            raise ValueError(f"{path}: main must be a .py file name in the plugin folder (got {main!r})")
        class_name = str(data.get("class", ""))
        if class_name and not CLASS_PATTERN.match(class_name):
            raise ValueError(f"{path}: class must be a Python class name (got {class_name!r})")
        types = data.get("types", [])
        types = [types] if isinstance(types, str) else types
        if not isinstance(types, list) or not all(isinstance(t, str) for t in types):
            raise ValueError(f'{path}: types must be a list of words, like ["bot", "game"] (got {types!r})')
        return cls(data["id"], str(data["name"]), str(data["version"]), int(data["api_version"]), path.parent,
                   main, class_name, str(data.get("description", "")), str(data.get("author", "")),
                   tuple(dict.fromkeys(t.strip().lower() for t in types if t.strip())),
                   _requires(path, data.get("requires", [])))


def _requires(path: Path, given) -> tuple[tuple[str, str], ...]:
    """["a", "b"] or {"a": "0.2.0", "b": ""} → (("a", ""), ("b", "")) / (("a", "0.2.0"), ("b", ""))."""
    pairs = list(given.items()) if isinstance(given, dict) else \
        [(name, "") for name in given] if isinstance(given, list) else None
    if pairs is None or not all(isinstance(n, str) and ID_PATTERN.match(n) and isinstance(v, str) for n, v in pairs):
        raise ValueError(f'{path}: requires must name plugin ids, like ["other"] or {{"other": "0.2.0"}} '
                         f"(got {given!r})")
    return tuple((name, version.strip()) for name, version in pairs)


def version_tuple(version: str) -> tuple[int, ...]:
    """"0.10.2" → (0, 10, 2); what isn't a number counts as 0 ("1.2.0-dev.1" → (1, 2, 0))."""
    parts = []
    for part in version.split("-")[0].split("."):
        parts.append(int(part) if part.isdigit() else 0)
    return tuple(parts)
