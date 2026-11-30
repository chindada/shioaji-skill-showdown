"""Tests for the ``python -m sjshowdown`` CLI (TASK section 4, spec 5.7).

Design: exit codes are 2 for usage errors, 1 for bad input, 0 for success;
the whole file is validated before anything is printed.
"""

from __future__ import annotations

import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from sjshowdown.cli import main

ROOT = Path(__file__).resolve().parent.parent
SESSION = str(ROOT / "testdata" / "session.jsonl")
HEADER = "code book trades volume notional vwap last bid ask bid_vol ask_vol mid suspended exchange last_datetime".split()


def test_table_output_for_session(capsys):
    """The default table shows the three session books in order.

    Design: spec 5.6 rows; 2330 common, 2890 common, 2890 odd.
    Implementation: splits each line on whitespace and checks key columns.
    Example: the 2890 common row contains ``29.775`` and the official time.
    """
    assert main([SESSION]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].split() == HEADER and len(lines) == 4
    assert lines[1].split()[:6] == ["2330", "common", "1", "3", "3255000", "1085"] and " yes " in lines[1]
    assert lines[2].split()[:2] == ["2890", "common"] and "29.775" in lines[2]
    assert "2026-05-21 09:20:39.959231" in lines[2] and " no " in lines[2]
    assert lines[3].split()[:2] == ["2890", "odd"]


def test_json_output_for_session(capsys):
    """``--json`` prints the same books with exact Decimal strings.

    Design: JSON never carries binary floats for money.
    Implementation: parses stdout and compares via ``Decimal``.
    Example: ``rows[1]["vwap"] == "29.9"``.
    """
    assert main(["--json", SESSION]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [(r["code"], r["intraday_odd"]) for r in rows] == [("2330", False), ("2890", False), ("2890", True)]
    assert Decimal(rows[0]["notional"]) == Decimal("3255000") and rows[0]["suspended"] is True and rows[0]["best_bid"] is None
    assert Decimal(rows[1]["vwap"]) == Decimal("29.9") and Decimal(rows[1]["mid"]) == Decimal("29.775")
    assert rows[1]["last_datetime"] == [2026, 5, 21, 9, 20, 39, 959231]
    assert Decimal(rows[2]["vwap"]) == Decimal("29.85") and rows[2]["tick_type"] == 2


@pytest.mark.parametrize("argv", [[], ["--bogus", SESSION], [SESSION, "extra"]])
def test_usage_errors_exit_2(argv, capsys):
    """Usage errors exit 2 and print nothing on stdout.

    Design: TASK exit code for usage errors.
    Implementation: missing path, unknown option, extra positional.
    Example: ``main([])`` returns 2.
    """
    assert main(argv) == 2
    assert capsys.readouterr().out == ""


def test_help_exits_0(capsys):
    """``--help`` is a success, not a usage error.

    Design: argparse's help exits 0.
    Implementation: calls ``main(["--help"])``.
    Example: returns 0.
    """
    assert main(["--help"]) == 0


@pytest.mark.parametrize("kind", ["missing", "directory"])  # directory: Review Focus 5
def test_unreadable_path_exits_1(kind, tmp_path, capsys):
    """A missing file or a directory exits 1 with one error line.

    Design: bad input, never a traceback (Review Focus 5 for directories).
    Implementation: a nonexistent path, and ``tmp_path`` itself.
    Example: stderr starts with ``sjshowdown: error: ``.
    """
    path = tmp_path / "missing.jsonl" if kind == "missing" else tmp_path
    assert main([str(path)]) == 1
    out, err = capsys.readouterr()
    assert out == "" and err.startswith("sjshowdown: error: ") and len(err.splitlines()) == 1


def test_malformed_line_exits_1_without_stdout(tmp_path, capsys):
    """A bad line exits 1, names the line, and prints no partial table.

    Design: validate the whole file before printing (#13, #15).
    Implementation: a valid line 1 and a broken line 2.
    Example: stderr contains ``:2:``.
    """
    path = tmp_path / "bad.jsonl"
    path.write_text('{"type": "tick", "data": {"code": "2890", "close": "29.9", "volume": 1}}\n{bad\n', encoding="utf-8")
    assert main([str(path)]) == 1
    out, err = capsys.readouterr()
    assert out == "" and err.startswith("sjshowdown: error: ") and ":2:" in err


def test_empty_file_succeeds(tmp_path, capsys):
    """An empty file succeeds: header only, or ``[]`` with ``--json``.

    Design: no events is not an error (spec 5.7).
    Implementation: an empty file, run in both output modes.
    Example: ``--json`` prints ``[]``.
    """
    path = tmp_path / "empty.jsonl"
    path.write_text("", encoding="utf-8")
    assert main([str(path)]) == 0
    assert [line.split() for line in capsys.readouterr().out.splitlines()] == [HEADER]
    assert main(["--json", str(path)]) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_tick_without_datetime_renders_dash(tmp_path, capsys):  # Review Focus 4
    """A tick without ``datetime`` renders ``-`` and JSON ``null``.

    Design: Review Focus 4; missing values never crash the renderer.
    Implementation: one tick with no timestamp fields.
    Example: the last table column is ``-``.
    """
    path = tmp_path / "nodt.jsonl"
    path.write_text('{"type": "tick", "data": {"code": "2890", "exchange": "TSE", "close": "29.9", "volume": 1}}\n', encoding="utf-8")
    assert main([str(path)]) == 0
    assert capsys.readouterr().out.splitlines()[1].split()[-1] == "-"
    assert main(["--json", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)[0]["last_datetime"] is None


def test_module_entry_point_runs_offline():
    """``python -m sjshowdown`` runs from the checkout root with no install.

    Design: TASK's documented command; ``-m`` puts the cwd on ``sys.path``.
    Implementation: a subprocess with ``cwd`` set to the checkout root.
    Example: ``--json`` output parses to three rows.
    """
    done = subprocess.run([sys.executable, "-m", "sjshowdown", "--json", "testdata/session.jsonl"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert len(json.loads(done.stdout)) == 3
