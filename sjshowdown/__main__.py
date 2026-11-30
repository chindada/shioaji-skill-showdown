"""``python -m sjshowdown PATH [--json]``: delegate to the CLI and exit with its code."""

from .cli import main

raise SystemExit(main())
