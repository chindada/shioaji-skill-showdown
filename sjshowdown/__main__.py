"""Module entry point for ``python -m sjshowdown``.

Design: TASK's documented command; running from the checkout root needs no
install because ``-m`` puts the current directory on ``sys.path``.
Implementation: delegates to ``sjshowdown.cli.main`` and exits with its status.

Example::

    $ python -m sjshowdown testdata/session.jsonl
"""

from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
