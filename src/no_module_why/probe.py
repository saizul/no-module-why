"""Ask another Python what it can import. Nothing of the wanted module is executed."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Runs inside the other Python, so it has to work with old versions too (3.6+). The first entry of sys.path is taken
# away while the helpers are imported: a json.py in the project must not break the check.
CODE = r"""
import os, sys
full = sys.path[:]
extra = [os.path.abspath(p) for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p]
sys.path[:] = [p for p in full if p and os.path.abspath(p) not in extra]
import json, sysconfig, types
from importlib.machinery import PathFinder
try:
    from importlib import metadata
except ImportError:
    metadata = None
sys.path[:] = full
name, first = sys.argv[1], sys.argv[2]
if first and not getattr(sys.flags, "safe_path", False):
    if sys.path and sys.path[0] == "":
        sys.path.pop(0)
    sys.path.insert(0, first)
parts, found, where, missing, plain = name.split("."), [], None, None, None
for i, part in enumerate(parts):
    full_name, spec = ".".join(parts[: i + 1]), None
    if i == 0:
        for finder in sys.meta_path:
            try:
                spec = finder.find_spec(full_name, None)
            except Exception:
                spec = None
            if spec:
                break
    elif where is None:
        plain = ".".join(parts[:i])
    else:
        spec = PathFinder.find_spec(full_name, where)
    if spec is None:
        missing = full_name
        break
    where = spec.submodule_search_locations
    where = None if where is None else list(where)
    if where is not None and full_name not in sys.modules:
        # an empty stand-in, because folders without __init__.py ask sys.modules for their parent
        sys.modules[full_name] = types.ModuleType(full_name)
        sys.modules[full_name].__path__ = where
    found.append({"name": full_name, "origin": spec.origin, "folders": where})
similar = set()
for folder in sys.path if missing == parts[0] else ():
    try:
        for entry in os.listdir(folder or "."):
            stem = entry[:-3] if entry.endswith(".py") else entry
            if stem.lower() == missing.lower() and stem != missing:
                similar.add(stem)
    except OSError:
        pass
dists = []
for d in metadata.distributions() if metadata else ():
    try:
        dists.append([d.metadata["Name"], d.version])
    except Exception:
        pass
stdlib = sysconfig.get_path("stdlib")
print("\n@@" + json.dumps({
    "version": list(sys.version_info[:3]), "executable": sys.executable, "prefix": sys.prefix,
    "base_prefix": sys.base_prefix, "path": sys.path, "found": found, "missing": missing, "plain": plain,
    "dists": dists, "similar": sorted(similar), "stdlib": stdlib,
    "stdlib_names": sorted(getattr(sys, "stdlib_module_names", ())),
    "managed": os.path.exists(os.path.join(stdlib, "EXTERNALLY-MANAGED")),
}))
"""


class ProbeError(Exception):
    """The Python could not be started or gave no answer."""


@dataclass
class Probe:
    python: str
    version: tuple[int, ...]
    executable: str
    prefix: str
    base_prefix: str
    path: list[str]
    found: list[dict[str, Any]]
    missing: str | None
    plain: str | None = None
    dists: dict[str, str] = field(default_factory=dict)
    stdlib_names: list[str] = field(default_factory=list)
    stdlib: str = ""
    managed: bool = False
    similar: list[str] = field(default_factory=list)

    @property
    def is_venv(self) -> bool:
        return self.prefix != self.base_prefix

    @property
    def text(self) -> str:
        kind = "virtual environment" if self.is_venv else "not a virtual environment"
        return f"{self.executable} ({'.'.join(map(str, self.version))}, {kind})"


def probe(python: str, name: str, first: str = "", cwd: str | None = None, timeout: float = 20) -> Probe:
    """Run the check in `python`. `first` is the folder of the script, empty for the current folder."""
    try:
        done = subprocess.run(
            [python, "-c", CODE, name, first],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ProbeError(f"{python}: {exc}") from exc
    marker = done.stdout.rfind("\n@@")
    if marker < 0:
        last = (done.stderr.strip().splitlines() or ["no output"])[-1]
        raise ProbeError(f"{python}: {last}")
    data = json.loads(done.stdout[marker + 3 :])
    return Probe(
        python=python,
        version=tuple(data["version"]),
        executable=data["executable"] or python,
        prefix=data["prefix"],
        base_prefix=data["base_prefix"],
        path=data["path"],
        found=data["found"],
        missing=data["missing"],
        plain=data["plain"],
        dists={n: v for n, v in data["dists"] if n},
        stdlib_names=data["stdlib_names"],
        stdlib=data["stdlib"],
        managed=data["managed"],
        similar=data["similar"],
    )


def candidates(cwd: Path) -> list[str]:
    """Other Pythons that are worth a look: environments in the project, then the ones in PATH."""
    out: list[str] = []
    names = ("python.exe",) if os.name == "nt" else ("python3", "python")
    folders = [Path(os.environ["VIRTUAL_ENV"])] if os.environ.get("VIRTUAL_ENV") else []
    for base in [cwd, *list(cwd.parents)[:2]]:
        folders += [base / n for n in (".venv", "venv", "env")]
    for folder in folders:
        for sub in ("bin", "Scripts"):
            hit = next((folder / sub / n for n in names if (folder / sub / n).is_file()), None)
            if hit:
                out.append(str(hit))
    versions = [f"python3.{n}" for n in range(9, 16)]
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        # the Windows folder WindowsApps holds only links to the store
        if not entry or "WindowsApps" in entry:
            continue
        for n in (*names, *(() if os.name == "nt" else versions)):
            file = Path(entry) / n
            if file.is_file() and os.access(file, os.X_OK):
                out.append(str(file))
    return list(dict.fromkeys(out))


def others(name: str, me: Probe, cwd: Path, limit: int = 12) -> list[Probe]:
    """Pythons with another prefix than `me` that do have the module installed."""
    seen, out = {me.prefix}, []
    neutral = me.stdlib if Path(me.stdlib).is_dir() else str(cwd)
    for python in candidates(cwd)[: limit * 2]:
        try:
            # started in a neutral folder: a file of the project must not count as installed
            other = probe(python, name, cwd=neutral, timeout=8)
        except ProbeError:
            continue
        if other.prefix in seen:
            continue
        seen.add(other.prefix)
        if other.missing is None:
            out.append(other)
        if len(seen) > limit:
            break
    return out
