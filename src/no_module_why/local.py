"""Look for the module among the files of the project."""

from __future__ import annotations

import os
from pathlib import Path

SKIP = {"node_modules", "__pycache__", "site-packages", "build", "dist", "venv", "env"}


def _match(entry: os.DirEntry[str], top: str) -> str | None:
    """The real name if this entry could be the module, also with other upper and lower case."""
    name = entry.name
    if name.lower() == f"{top.lower()}.py" and entry.is_file():
        return name[:-3]
    if name.lower() == top.lower() and entry.is_dir():
        try:
            with os.scandir(entry.path) as inner:
                if any(e.name.endswith(".py") for e in inner):
                    return name
        except OSError:
            return None
    return None


def search(top: str, start: Path, depth: int = 3, limit: int = 4000) -> list[tuple[Path, str]]:
    """Folders that contain the module, with its real name: below `start` and beside its two parents."""
    hits: list[tuple[Path, str]] = []
    count = 0
    queue: list[tuple[Path, int]] = [(start, 0)]
    while queue and count < limit:
        folder, level = queue.pop(0)
        try:
            entries = sorted(os.scandir(folder), key=lambda e: e.name)
        except OSError:
            continue
        for entry in entries:
            count += 1
            real = _match(entry, top)
            if real:
                hits.append((folder, real))
            elif level < depth and not entry.name.startswith(".") and entry.name not in SKIP:
                try:
                    if entry.is_dir(follow_symlinks=False):
                        queue.append((Path(entry.path), level + 1))
                except OSError:
                    continue
    home = Path.home()
    for parent in list(start.parents)[:2]:
        if parent in (home, Path(parent.anchor)):
            break
        try:
            with os.scandir(parent) as it:
                hits += [(parent, real) for e in it if (real := _match(e, top))]
        except OSError:
            continue
    return list(dict.fromkeys(hits))
