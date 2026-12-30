#!/usr/bin/env python3
"""Arjé, formerly UFD: one command for every tool.

  arje.py list                               what exists, when to use it and an example
  arje.py run TOOL SPEC --out ARTIFACT       run a tool and save its artifact
  arje.py verify ARTIFACT [--spec SPEC]      recognize the artifact and check it
  arje.py NAME ...                           the same as ufd_NAME.py ..., for example: arje.py certify --help

The ufd_*.py files keep their names and still work. Saved results store the name and the exact
hash of the tool that made them, so renaming those files would stop old results from verifying.
"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ufd  # noqa: E402


def script(name: str) -> Path | None:
    """The file behind a name of the catalog or of a ufd_NAME.py file."""
    file = ufd.TOOLS[name].script if name in ufd.TOOLS else f"ufd_{name.replace('-', '_')}.py"
    return HERE / file if file in {path.name for path in HERE.glob("ufd_*.py")} else None


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    if argv[0] in ("list", "run", "verify"):
        return ufd.main(argv)
    path = script(argv[0])
    if path is None:
        print(f"no tool is called {argv[0]!r}. See: arje.py list", file=sys.stderr)
        return 2
    sys.argv = [str(path), *argv[1:]]
    runpy.run_path(str(path), run_name="__main__")
    return 0


if __name__ == "__main__":
    sys.exit(main())
