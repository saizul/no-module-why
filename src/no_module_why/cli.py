"""Command line."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import textwrap
from pathlib import Path

from . import __version__
from .diagnose import RELATIVE, Finding, diagnose, parse
from .local import search
from .probe import Probe, ProbeError, others, probe


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="no-module-why",
        description='Find out why Python says "No module named ...". Reads only, installs nothing.',
        epilog="Exit codes: 0 module is found, 1 module is missing or hidden, 2 bad arguments, 3 Python did not start.",
    )
    p.add_argument(
        "what", help="import name (yaml, app.core), the error message, or - for a traceback on standard input"
    )
    p.add_argument("--python", metavar="PATH", help="the Python that shows the error (default: python3 in PATH)")
    p.add_argument("--script", metavar="FILE", help="the file you start: its folder is searched first")
    p.add_argument("--no-scan", action="store_true", help="do not start other Pythons that are found")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.add_argument("--version", action="version", version=f"no-module-why {__version__}")
    return p


def _default_python() -> str:
    names = ("python", "py") if sys.platform == "win32" else ("python3", "python")
    return next((hit for n in names if (hit := shutil.which(n))), sys.executable)


def _wrap(text: str, first: str, rest: str) -> str:
    return textwrap.fill(
        text, 110, initial_indent=first, subsequent_indent=rest, break_long_words=False, break_on_hyphens=False
    )


def _show(name: str, me: Probe, findings: list[Finding]) -> str:
    lines = [f"no-module-why {__version__}: {name}", "", f"  python        {me.text}"]
    lines.append(f"  first folder  {me.path[0] if me.path and me.path[0] else '(current folder)'}")
    if me.found and me.missing is None:
        last = me.found[-1]
        lines.append(f"  found         {last['origin'] or ', '.join(last['folders'] or [])}")
    lines.append("")
    if not findings:
        lines += [f"OK       This Python finds {name}. If your program does not, it uses another Python:"]
        lines += ["         print sys.executable inside the program and pass that path with --python."]
    for f in findings:
        lines.append(_wrap(f.text, "PROBLEM  ", " " * 9))
        lines += [f"         - {fix}" for fix in f.fixes]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    text = sys.stdin.read() if args.what == "-" else args.what
    script = args.script
    if RELATIVE in text:
        print("PROBLEM  A file that uses 'from .x import y' was started directly, so Python does not know its package.")
        print("         - Go to the folder above the package and start it with: python -m package.module")
        return 1
    name, seen = parse(text)
    script = script or seen
    if name is None:
        name = text.strip()
    if not re.fullmatch(r"[^\W\d]\w*(\.[^\W\d]\w*)*", name):
        parser.error(f"no module name found in {name[:80]!r}")
    first = ""
    if script:
        if not Path(script).is_file():
            if args.script:
                parser.error(f"no such file: {script}")
            script = None
        else:
            first = str(Path(script).resolve().parent)
    cwd = Path.cwd()
    try:
        me = probe(args.python or _default_python(), name, first)
    except ProbeError as exc:
        print(f"no-module-why: {exc}", file=sys.stderr)
        return 3
    top = name.split(".")[0]
    missing_top = me.missing is not None and not me.found
    local = search(top, cwd) if missing_top else []
    elsewhere = others(name, me, cwd) if missing_top and not local and not args.no_scan else []
    findings = diagnose(name, me, elsewhere, local, cwd, Path(script) if script else None)
    if args.json:
        data = {
            "module": name,
            "found": me.missing is None,
            "python": {"executable": me.executable, "version": ".".join(map(str, me.version)), "venv": me.is_venv},
            "path": me.path,
            "origin": me.found[-1]["origin"] if me.found and me.missing is None else None,
            "findings": [{"code": f.code, "text": f.text, "fixes": f.fixes} for f in findings],
        }
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(_show(name, me, findings))
    return 1 if findings else 0
