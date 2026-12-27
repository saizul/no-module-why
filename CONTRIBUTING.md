# Contributing to no-module-why

Thanks for helping out.

## Development setup

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
```

All four must pass; CI runs them on Python 3.10 to 3.14.

## Good first issues

- Add a package whose import name differs from its name for pip (`names.py`)
- Read the search path of a Jupyter kernel
- Show the package that imports the missing module

## Pull requests

- One change per PR, with a test.
- Update `CHANGELOG.md` under *Unreleased*.
- A new cause needs a real example in the tests.
- Keep the tool dependency-free (standard library only).
