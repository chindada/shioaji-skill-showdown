"""Source-level rules that the runtime cannot check on this box.

Design: the target is Python 3.8+, but only 3.13 and 3.11 are installed
offline, so the 3.8 grammar is enforced by parsing every source file with
``ast.parse(feature_version=(3, 8))``.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_sources_parse_as_python_38():
    """Every package and test module parses under the Python 3.8 grammar.

    Design: catches 3.10+ syntax (``match``, parenthesized ``with``) before
    it ships to a 3.8 user. The subset assertion keeps the check from passing
    vacuously when the package files are missing.
    Implementation: globs ``sjshowdown/*.py`` and ``tests/*.py`` and parses
    each one with ``feature_version=(3, 8)``.
    Example: a ``match x:`` statement in ``sjshowdown/book.py`` raises
    ``SyntaxError: Pattern matching is only supported in Python 3.10``.
    """
    files = sorted((ROOT / "sjshowdown").glob("*.py")) + sorted((ROOT / "tests").glob("*.py"))
    names = {p.relative_to(ROOT).as_posix() for p in files}
    assert {"sjshowdown/__init__.py", "sjshowdown/events.py"} <= names
    for path in files:
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path), feature_version=(3, 8))
