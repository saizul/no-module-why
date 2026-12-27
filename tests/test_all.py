from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import venv
from pathlib import Path

import pytest

from no_module_why import cli, diagnose
from no_module_why.names import PACKAGE, REMOVED
from no_module_why.probe import Probe, ProbeError, probe

NEW = sys.version_info


def run(capsys, *args: str) -> tuple[int, dict]:
    code = cli.main([*args, "--json"])
    return code, json.loads(capsys.readouterr().out)


def codes(data: dict) -> list[str]:
    return [f["code"] for f in data["findings"]]


@pytest.fixture
def here(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PYTHONPATH", raising=False)
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    monkeypatch.setenv("PATH", "")
    return tmp_path


def envpy(folder: Path) -> Path:
    return folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def test_found(here, capsys):
    code, data = run(capsys, "email.mime.text", "--python", sys.executable)
    assert (code, data["found"], data["findings"]) == (0, True, [])


def test_not_installed(here, capsys):
    code, data = run(capsys, "qqnotthere", "--python", sys.executable)
    assert code == 1 and codes(data) == ["not-installed"]
    assert "-m pip install qqnotthere" in " ".join(data["findings"][0]["fixes"])


@pytest.mark.parametrize("name", ["cv2", "bs4", "zmq"])
def test_other_name(here, capsys, name):
    _, data = run(capsys, name, "--python", sys.executable)
    assert codes(data) == ["other-name"] and PACKAGE[name] in data["findings"][0]["text"]


def test_message_and_traceback(here, capsys, monkeypatch):
    _, data = run(capsys, "ModuleNotFoundError: No module named 'cv2'", "--python", sys.executable)
    assert data["module"] == "cv2"
    (here / "pkg").mkdir()
    (here / "pkg" / "tools.py").write_text("")
    (here / "scripts").mkdir()
    script = here / "scripts" / "run.py"
    script.write_text("from pkg import tools\n")
    done = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    monkeypatch.setattr("sys.stdin", io.StringIO(done.stderr))
    code, data = run(capsys, "-", "--python", sys.executable)
    assert code == 1 and data["module"] == "pkg" and codes(data) == ["own-code"]


def test_own_code_with_module_start(here, capsys):
    (here / "app" / "core").mkdir(parents=True)
    (here / "app" / "core" / "tools.py").write_text("")
    (here / "app" / "main.py").write_text("from app.core import tools\n")
    (here / "pyproject.toml").write_text("")
    _, data = run(capsys, "app.core", "--script", "app/main.py", "--python", sys.executable)
    assert codes(data) == ["own-code"]
    fixes = data["findings"][0]["fixes"]
    assert fixes[0].endswith("-m app.main") and "pip install -e" in fixes[1]
    # from the project folder it is found
    assert run(capsys, "app.core", "--python", sys.executable)[0] == 0


def test_shadow(here, capsys):
    (here / "random.py").write_text("raise SystemExit('must not run')\n")
    code, data = run(capsys, "random", "--python", sys.executable)
    assert code == 1 and codes(data) == ["shadow"]


def test_shadow_of_a_helper_and_not_a_package(here, capsys):
    (here / "json.py").write_text("raise SystemExit('must not run')\n")
    _, data = run(capsys, "json.decoder", "--python", sys.executable)
    assert codes(data) == ["shadow", "not-a-package"]


def test_shadow_through_pythonpath(here, capsys, monkeypatch):
    (here / "lib").mkdir()
    (here / "lib" / "json.py").write_text("raise SystemExit('must not run')\n")
    monkeypatch.setenv("PYTHONPATH", str(here / "lib"))
    assert codes(run(capsys, "json", "--python", sys.executable)[1]) == ["shadow"]


def test_no_submodule(here, capsys):
    _, data = run(capsys, "email.nothing", "--python", sys.executable)
    assert codes(data) == ["no-submodule"]


def test_case(here, capsys):
    (here / "sub").mkdir()
    (here / "sub" / "Helper.py").write_text("")
    _, data = run(capsys, "helper", "--python", sys.executable)
    assert codes(data) == ["case"]


def test_case_of_an_installed_module(here, capsys):
    (here / "Qqmod.py").write_text("")
    code, data = run(capsys, "qqmod", "--python", sys.executable)
    assert code == 1 and codes(data) == ["case"]


def test_python2(here, capsys):
    assert codes(run(capsys, "urllib2", "--python", sys.executable)[1]) == ["python2"]


@pytest.mark.skipif(NEW < (3, 12), reason="still there")
def test_removed(here, capsys):
    assert codes(run(capsys, "imp", "--python", sys.executable)[1]) == ["removed"]


@pytest.mark.skipif(NEW >= (3, 12), reason="gone")
def test_not_yet_removed(here, capsys):
    assert run(capsys, "imp", "--python", sys.executable)[0] == 0


def test_table_of_removed_modules_is_right():
    """Compare with the Python that runs the tests."""
    for name, (since, _) in REMOVED.items():
        assert (name in sys.stdlib_module_names) == (NEW[:2] < since), name


def test_other_python(here, capsys):
    for n in ("one", ".venv"):
        venv.create(here / n, with_pip=False, symlinks=os.name != "nt")
    site = subprocess.run(
        [envpy(here / ".venv"), "-c", "import sysconfig;print(sysconfig.get_path('purelib'))"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    (Path(site) / "qqonly.py").write_text("raise SystemExit('must not run')\n")
    me = str(envpy(here / "one"))
    code, data = run(capsys, "qqonly", "--python", me)
    assert code == 1 and codes(data) == ["other-python"]
    assert ".venv" in data["findings"][0]["text"]
    assert codes(run(capsys, "qqonly", "--python", me, "--no-scan")[1]) == ["not-installed"]


def fake(**kw) -> Probe:
    base = {
        "python": "p",
        "version": (3, 13, 0),
        "executable": "/usr/bin/python3",
        "prefix": "/usr",
        "base_prefix": "/usr",
        "path": [""],
        "found": [],
        "missing": "x",
        "stdlib_names": ["random", "tkinter"],
    }
    return Probe(**{**base, **kw})


def test_rules_without_a_real_python():
    def one(name, **kw):
        return diagnose.diagnose(name, fake(missing=name, **kw), [], [], Path("/nowhere"))

    assert one("tkinter")[0].code == "system-part"
    assert "setuptools<82" in one("pkg_resources")[0].fixes[0]
    assert one("yaml", dists={"pyyaml": "6.0"})[0].code == "broken-install"
    assert [f.code for f in one("randm")] == ["typo", "not-installed"]
    assert ".venv/bin/python -m pip install requests" in one("requests", managed=True)[0].fixes[0]
    assert one("Requests", similar=["requests"])[0].code == "case"


def test_relative(capsys):
    assert cli.main(["ImportError: attempted relative import with no known parent package"]) == 1
    assert "python -m package.module" in capsys.readouterr().out


def test_bad_input(here, capsys):
    for args in (["not a name!"], ["yaml", "--script", "nope.py"]):
        with pytest.raises(SystemExit) as e:
            cli.main(args)
        assert e.value.code == 2
    assert cli.main(["yaml", "--python", str(here / "nope")]) == 3


def test_text_output(here, capsys):
    assert cli.main(["cv2", "--python", sys.executable]) == 1
    out = capsys.readouterr().out
    assert "PROBLEM" in out and "opencv-python" in out
    assert cli.main(["json", "--python", sys.executable]) == 0
    assert "OK" in capsys.readouterr().out


def test_probe_error(here):
    with pytest.raises(ProbeError):
        probe(str(here / "nope"), "x")
