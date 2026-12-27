"""Turn the facts into causes."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from pathlib import Path

from .names import PACKAGE, PYTHON2, REMOVED, SYSTEM
from .probe import Probe

RELATIVE = "attempted relative import with no known parent package"


@dataclass
class Finding:
    code: str
    text: str
    fixes: list[str] = field(default_factory=list)


def normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def quoted(path: str) -> str:
    return f'"{path}"' if " " in path else path


def _inside(file: str | None, folder: str) -> bool:
    if not file or not folder:
        return False
    try:
        return Path(file).resolve().is_relative_to(Path(folder).resolve())
    except OSError:
        return False


def shadows(me: Probe) -> Finding | None:
    """A file of the project that hides a module of Python itself."""
    if not me.found:
        return None
    first = me.found[0]
    origin = first["origin"]
    if first["name"] in me.stdlib_names and origin and origin not in ("built-in", "frozen"):
        in_python = _inside(origin, me.stdlib) or _inside(origin, me.base_prefix)
        if not in_python and "setuptools" not in origin:
            return Finding(
                "shadow",
                f"Your file {origin} has the same name as the module {first['name']} of Python and is used instead.",
                [f"Rename {Path(origin).name}, for example to my_{Path(origin).name}"],
            )
    return None


def diagnose(
    name: str, me: Probe, others: list[Probe], local: list[tuple[Path, str]], cwd: Path, script: Path | None = None
) -> list[Finding]:
    """Causes, the most certain one first. An empty list means that the module is found and nothing is odd."""
    shadow = shadows(me)
    if me.missing is None:
        return [shadow] if shadow else []
    top = name.split(".")[0]
    py = quoted(me.executable)
    out: list[Finding] = []

    if me.found:  # the first part exists, a later part does not
        first = me.found[0]
        if shadow:
            out.append(shadow)
        if me.plain:
            place = me.found[-1]["origin"]
            text = f"{me.plain} is a single file ({place}), not a package, so {me.missing} cannot be inside it."
            fixes = [] if shadow else ["If you did not mean this file, rename it: it is found before the package"]
            out.append(Finding("not-a-package", text, fixes))
        else:
            folders = ", ".join(first["folders"] or [])
            out.append(
                Finding(
                    "no-submodule",
                    f"{first['name']} is there ({folders}), but it has no {me.missing}.",
                    ["Compare the version you have with the one in the documentation", "Check the spelling"],
                )
            )
        return out

    if top in PYTHON2:
        return [Finding("python2", f"{top} is a name from Python 2.", [f"Use {PYTHON2[top]}"])]

    if top in REMOVED and me.version[:2] >= REMOVED[top][0]:
        since, instead = REMOVED[top]
        text = (
            f"{top} was removed from Python in version {since[0]}.{since[1]}. You use {me.version[0]}.{me.version[1]}."
        )
        fixes = [f"Instead: {instead}"] if instead else []
        fixes.append("If a package imports it, update that package first")
        return [Finding("removed", text, fixes)]

    if top in SYSTEM:
        return [Finding("system-part", f"{top} belongs to Python, but this Python does not have it.", [SYSTEM[top]])]

    if me.similar:
        text = f"{me.similar[0]} is there, but not {top}. Upper and lower case count in Python."
        return [Finding("case", text, [f"Write: import {me.similar[0]}"])]

    same_case = [folder for folder, real in local if real == top]
    other_case = [(folder, real) for folder, real in local if real != top]
    if same_case:
        folder = same_case[0]
        shown = "the current folder" if folder == cwd else str(folder)
        fixes = []
        if script and script.resolve().is_relative_to(folder.resolve()):
            dotted = ".".join(script.resolve().relative_to(folder.resolve()).with_suffix("").parts)
            fixes.append(f"cd {quoted(str(folder))} && {py} -m {dotted}")
        else:
            fixes.append(f"Start from {quoted(str(folder))} with: {py} -m package.module")
        project = next((p for p in (folder, folder.parent) if (p / "pyproject.toml").is_file()), None)
        if project:
            fixes.append(f"Or install your project: {py} -m pip install -e {quoted(str(project))}")
        out.append(
            Finding(
                "own-code",
                f"{top} is your own code in {shown}, but that folder is not in the search path of this start.",
                fixes,
            )
        )
        return out
    if other_case:
        folder, real = other_case[0]
        out.append(
            Finding(
                "case",
                f"There is {folder / real}, with other upper and lower case. Linux treats these as two names.",
                [f"Write: import {real}"],
            )
        )
        return out

    package = PACKAGE.get(top)
    wanted = {normal(top), normal(re.split(r"[<>=]", package)[0])} if package else {normal(top)}
    if top == "pkg_resources":
        out.append(
            Finding(
                "removed",
                "pkg_resources was a part of setuptools and was removed in setuptools 82.",
                [f'{py} -m pip install "setuptools<82"', "Better: update the package that still imports it"],
            )
        )
        return out

    if others:
        listed = "; ".join(o.text for o in others[:3])
        fixes = [f"Run your program with {quoted(others[0].executable)}"]
        fixes.append(f"Or install it here: {_install(py, top, package)}")
        out.append(Finding("other-python", f"{top} is installed, but for another Python: {listed}.", fixes))
        return out

    have = [d for d in me.dists if normal(d) in wanted]
    if have:
        out.append(
            Finding(
                "broken-install",
                f"The package {have[0]} {me.dists[have[0]]} is installed here, but it does not provide {top}.",
                [
                    f"{py} -m pip install --force-reinstall --no-deps {have[0]}",
                    "Or it is another package with that name",
                ],
            )
        )
        return out

    near = difflib.get_close_matches(top, me.stdlib_names, n=1, cutoff=0.84)
    if near and not package:
        out.append(Finding("typo", f"Python itself has a module {near[0]}. Is it a typing mistake?", []))

    if package:
        text = f"The package for {top} has another name: {package}. It is not installed in this Python."
        out.append(Finding("other-name", text, [_install(py, top, package)]))
    else:
        fixes = [_install(py, top, None)]
        fixes.append(f"First check on https://pypi.org/project/{normal(top)}/ that this is the package you mean")
        out.append(Finding("not-installed", f"{top} is not installed in this Python.", fixes))
    if me.managed and not me.is_venv:
        out[-1].fixes[0] = (
            "This Python belongs to the system. Make an environment: python3 -m venv .venv, then "
            + _install(".venv/bin/python", top, package)
        )
    return out


def _install(py: str, top: str, package: str | None) -> str:
    target = package or top
    return f"{py} -m pip install " + (f'"{target}"' if "<" in target else target)


def parse(text: str) -> tuple[str | None, str | None]:
    """Module name and script from an error message or a whole traceback."""
    names = re.findall(r"No module named '?([\w.]+)'?", text)
    files = re.findall(r'File "([^"<]+)", line \d+', text)
    return (names[-1] if names else None), (files[0] if files else None)
