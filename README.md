# no-module-why

[![CI](https://github.com/saizul/no-module-why/actions/workflows/ci.yml/badge.svg)](https://github.com/saizul/no-module-why/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![No dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

Find out **why Python says `ModuleNotFoundError: No module named ...`**.

It asks the Python that shows the error what it can import, and names the cause. It reads only: it installs nothing, and
the module you ask about is never executed.

| Cause | Example |
| --- | --- |
| Installed for another Python | `requests` is in `.venv`, the program runs with `/usr/bin/python3` |
| The package has another name | `cv2` comes from `opencv-python`, `yaml` from `PyYAML` |
| Your own code, started in a way that hides it | `python app/main.py` instead of `python -m app.main` |
| Your file has the name of a module | `random.py` or `json.py` in the project |
| Removed from Python | `distutils`, `imp`, `cgi`, `telnetlib`; `pkg_resources` from setuptools 82 |
| Upper and lower case | `import helper`, but the file is `Helper.py` |
| Name from Python 2 | `urllib2`, `ConfigParser` |
| Not installed | with a reminder to check the name on PyPI first |

## Install

```bash
pipx install git+https://github.com/saizul/no-module-why
# or, in a virtual environment
pip install git+https://github.com/saizul/no-module-why
```

The tool needs Python 3.10+ and only the standard library. The Python that it checks can be older (written for 3.6+,
tested with 3.9 to 3.14).

## Usage

```bash
no-module-why yaml
no-module-why cv2 --python .venv/bin/python
no-module-why app.core --script app/main.py
python app/main.py 2>&1 | no-module-why -
```

| Option | Meaning |
| --- | --- |
| `--python PATH` | the Python that shows the error. Without it: `python3` in `PATH` |
| `--script FILE` | the file you start. Python searches its folder first, not the current one |
| `--no-scan` | do not start other Pythons that are found |
| `--json` | machine-readable output |

Exit codes: `0` the module is found, `1` missing or hidden, `2` bad arguments, `3` Python did not start.

## Example

```text
no-module-why 0.1.0: requests

  python        /usr/local/bin/python3 (3.13.18, not a virtual environment)
  first folder  (current folder)

PROBLEM  requests is installed, but for another Python: /tmp/proj/.venv/bin/python3 (3.13.18, virtual
         environment).
         - Run your program with /tmp/proj/.venv/bin/python3
         - Or install it here: /usr/local/bin/python3 -m pip install requests
```

## Good to know

- A traceback does not contain the path of Python. If the tool finds the module, your program uses another Python:
  print `sys.executable` in the program and pass it with `--python`.
- To find other environments, it starts the Pythons in `PATH` and in `.venv`, `venv` and `env` of the project and its two
  parent folders. Use `--no-scan` in a folder that you do not trust.
- The list of packages with other names is short and made by hand. An unknown name is not looked up on the internet.
  Anyone can upload a package with a similar name, so check the page on PyPI before you install.
- Import hooks that your program sets up itself are not known to the tool.

## Related

- [not-json-why](https://github.com/saizul/not-json-why): why a response is not JSON
- [exit-why](https://github.com/saizul/exit-why): why a container ended with exit code 137

## License

MIT, by [Saizul Amin](https://saizul.com/).
