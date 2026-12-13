from pathlib import Path


def folder_files(folder: str, patterns: str = "*", sub_folders: bool = False) -> list[str]:
    """The files in a folder whose name fits one of the patterns ("*.jpg, *.png", "lizard.*"; case doesn't
    count), as full paths A-Z. With sub_folders, those in its sub folders too. Folders themselves aren't listed."""
    where = Path(str(folder).strip().strip('"'))
    if not str(folder).strip():
        raise ValueError("Pick a folder")
    if not where.is_dir():
        raise ValueError(f"There's no folder {where}")
    found: dict[str, Path] = {}
    for pattern in [p.strip() for p in str(patterns).split(",") if p.strip()] or ["*"]:
        matches = (where.rglob if sub_folders else where.glob)(pattern, case_sensitive=False)
        found.update((str(path), path) for path in matches if path.is_file())
    return sorted(found, key=lambda name: (str(Path(name).parent).casefold(), Path(name).name.casefold()))
