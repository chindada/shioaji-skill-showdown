"""CLI behaviour at ``sjshowdown.cli.main(argv)`` (seam S2), plus one real ``python -m`` run."""

import json
import subprocess
import sys

import pytest

from sjshowdown.cli import main


# Exact default table for the shared session (SPEC: CLI → Default table → Rendering for the shared session fixture).
SESSION_TABLE = (
    "code  exchange  trades  volume  notional   vwap  last    bid  bid_vol   ask  ask_vol     mid  suspended\n"
    "----  --------  ------  ------  --------  -----  ----  -----  -------  ----  -------  ------  ---------\n"
    "2330  TSE            2       4   4040000   1010  1015      -        -     -        -       -  no\n"
    "2890  TSE            3       5  149700.0  29.94  29.8  29.75      337  29.8       37  29.775  no\n"
)


def test_session_prints_the_aligned_common_stock_table(capsys, session_path):
    exit_code = main([str(session_path)])

    out, err = capsys.readouterr()
    assert (exit_code, out, err) == (0, SESSION_TABLE, "")


# Expected --json content for the shared session
# (SPEC: CLI → `--json`; values from SPEC: Testing Decisions → Oracle).
SESSION_JSON = [
    {
        "code": "2330",
        "trade_count": 2,
        "volume": 4,
        "notional": "4040000",
        "vwap": "1010",
        "last_price": "1015",
        "last_exchange": "TSE",
        "last_datetime": [2026, 5, 21, 9, 59, 0, 0],
        "last_tick_type": 2,
        "best_bid": None,
        "best_ask": None,
        "best_bid_volume": None,
        "best_ask_volume": None,
        "mid": None,
        "suspended": False,
    },
    {
        "code": "2890",
        "trade_count": 3,
        "volume": 5,
        "notional": "149700.0",
        "vwap": "29.94",
        "last_price": "29.8",
        "last_exchange": "TSE",
        "last_datetime": [2026, 5, 21, 10, 0, 0, 0],
        "last_tick_type": 2,
        "best_bid": "29.75",
        "best_ask": "29.8",
        "best_bid_volume": 337,
        "best_ask_volume": 37,
        "mid": "29.775",
        "suspended": False,
    },
]


def test_json_flag_prints_full_summaries_with_decimals_as_exact_strings(capsys, session_path):
    exit_code = main([str(session_path), "--json"])

    out, err = capsys.readouterr()
    assert (exit_code, out, err) == (0, json.dumps(SESSION_JSON, indent=2) + "\n", "")


@pytest.mark.parametrize(
    "argv, expected_code, usage_stream",
    [
        ([], 2, "err"),
        (["a.jsonl", "b.jsonl"], 2, "err"),
        (["--bogus", "a.jsonl"], 2, "err"),
        (["--help"], 0, "out"),
    ],
)
def test_usage_errors_return_2_and_help_returns_0(argv, expected_code, usage_stream, capsys):
    exit_code = main(argv)

    captured = capsys.readouterr()
    stream = captured.out if usage_stream == "out" else captured.err
    assert (exit_code, stream.startswith("usage: sjshowdown")) == (expected_code, True)


def test_missing_file_exits_1_with_a_message_and_no_output(tmp_path, capsys):
    exit_code = main([str(tmp_path / "missing.jsonl")])

    out, err = capsys.readouterr()
    assert (exit_code, out, err.startswith("sjshowdown: "), "missing.jsonl" in err) == (1, "", True, True)


VALID_TICK_LINE = '{"type": "tick", "data": {"code": "2890", "close": "29.9", "volume": 1}}'


def run_on_lines(tmp_path, capsys, *lines):
    """Write the given lines to a session file, run the CLI on it, return (code, out, err, path)."""
    session = tmp_path / "session.jsonl"
    session.write_text("\n".join(lines) + "\n", encoding="utf-8")
    exit_code = main([str(session)])
    out, err = capsys.readouterr()
    return exit_code, out, err, session


def test_invalid_json_line_exits_1_naming_file_and_line_with_no_stdout(tmp_path, capsys):
    exit_code, out, err, session = run_on_lines(tmp_path, capsys, VALID_TICK_LINE, "", "{not json")

    assert (exit_code, out, err.startswith(f"sjshowdown: {session}:3: ")) == (1, "", True)


@pytest.mark.parametrize(
    "bad_line",
    [
        '{"type": "quote", "data": {"code": "2890"}}',
        '{"data": {"code": "2890", "close": "29.9", "volume": 1}}',
        '{"type": "tick"}',
        '{"type": "tick", "data": ["2890", "29.9", 1]}',
        '["tick", {"code": "2890"}]',
    ],
)
def test_bad_envelope_exits_1_naming_file_and_line(bad_line, tmp_path, capsys):
    exit_code, out, err, session = run_on_lines(tmp_path, capsys, VALID_TICK_LINE, bad_line)

    assert (exit_code, out, err.startswith(f"sjshowdown: {session}:2: ")) == (1, "", True)


def test_bad_field_exits_1_naming_file_and_line(tmp_path, capsys):
    bad_line = '{"type": "tick", "data": {"code": "2890", "close": "29.9", "volume": true}}'

    exit_code, out, err, session = run_on_lines(tmp_path, capsys, VALID_TICK_LINE, bad_line)

    assert (exit_code, out, err.startswith(f"sjshowdown: {session}:2: volume: ")) == (1, "", True)


def test_non_utf8_file_exits_1_with_a_message_and_no_output(tmp_path, capsys):
    session = tmp_path / "big5.jsonl"
    session.write_bytes(b'{"type": "tick", "data": {"code": "\xa5\xc3"}}\n')

    exit_code = main([str(session)])

    out, err = capsys.readouterr()
    assert (exit_code, out, err.startswith("sjshowdown: ")) == (1, "", True)


HEADER_ONLY_TABLE = (
    "code  exchange  trades  volume  notional  vwap  last  bid  bid_vol  ask  ask_vol  mid  suspended\n"
    "----  --------  ------  ------  --------  ----  ----  ---  -------  ---  -------  ---  ---------\n"
)
SIMTRADE_ONLY_LINE = '{"type": "tick", "data": {"code": "2884", "close": "33.5", "volume": 5, "simtrade": true}}'


@pytest.mark.parametrize("lines", [[], ["", "   "], [SIMTRADE_ONLY_LINE]], ids=["empty", "blank", "simtrade-only"])
@pytest.mark.parametrize("flags, expected_out", [([], HEADER_ONLY_TABLE), (["--json"], "[]\n")], ids=["table", "json"])
def test_input_with_no_known_code_prints_empty_output_and_exits_0(lines, flags, expected_out, tmp_path, capsys):
    session = tmp_path / "quiet.jsonl"
    session.write_text("".join(line + "\n" for line in lines), encoding="utf-8")

    exit_code = main([str(session)] + flags)

    out, err = capsys.readouterr()
    assert (exit_code, out, err) == (0, expected_out, "")


def test_python_dash_m_entry_point_prints_the_session_table(repo_root):
    # The single subprocess smoke test (seam S2's outer edge): the real module entry and exit status.
    completed = subprocess.run(
        [sys.executable, "-m", "sjshowdown", "testdata/session.jsonl"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert (completed.returncode, completed.stdout, completed.stderr) == (0, SESSION_TABLE, "")


@pytest.mark.parametrize(
    "bad_line, field",
    [
        ('{"type": "bid_ask", "data": {"code": "2890", "bid_price": "31", "ask_price": "32", "bid_volume": [5]}}', "bid_price"),
        ('{"type": "bid_ask", "data": {"code": "2890", "bid_price": null}}', "bid_price"),
        ('{"type": "bid_ask", "data": {"code": "2890", "bid_volume": 337}}', "bid_volume"),
    ],
    ids=["string", "null", "scalar"],
)
def test_non_array_book_list_exits_1_naming_file_line_and_field(bad_line, field, tmp_path, capsys):
    # SPEC: Event types and loading → Book list fields.
    # These lines once gave exit 0 with bid/ask/mid 3, or a traceback.
    exit_code, out, err, session = run_on_lines(tmp_path, capsys, VALID_TICK_LINE, bad_line)

    assert (exit_code, out, err.startswith(f"sjshowdown: {session}:2: {field}: ")) == (1, "", True)


@pytest.mark.parametrize("bad_type", ["[]", '["tick"]', "{}"], ids=["empty-array", "array", "object"])
def test_non_string_type_tag_exits_1_naming_file_and_line(bad_type, tmp_path, capsys):
    # SPEC: JSONL envelope — a non-string `type` is bad input (an unhashable tag once crashed the lookup).
    bad_line = '{"type": ' + bad_type + ', "data": {"code": "2890"}}'

    exit_code, out, err, session = run_on_lines(tmp_path, capsys, VALID_TICK_LINE, bad_line)

    assert (exit_code, out, err.startswith(f"sjshowdown: {session}:2: type: ")) == (1, "", True)


def test_decimal_overflow_while_aggregating_exits_1_with_a_message_and_no_output(tmp_path, capsys):
    # SPEC: CLI → Exit codes (1) — close 1e999999 loads, then close * volume * 1000 overflows while aggregating.
    huge_line = '{"type": "tick", "data": {"code": "2890", "close": "1e999999", "volume": 1}}'

    exit_code, out, err, _ = run_on_lines(tmp_path, capsys, huge_line)

    assert (exit_code, out, err.startswith("sjshowdown: "), "Traceback" in err) == (1, "", True, False)


DEEPLY_NESTED_LINE = "[" * 100000
OVER_LONG_INT_LINE = '{"type": "tick", "data": {"code": "2890", "close": "29.9", "volume": ' + "9" * 4301 + "}}"
HUGE_EXPONENT_LINE = (
    '{"type": "tick", "data": {"code": "2890", "close": "29.9", "volume": 1, "total_amount": 1e9999999999999999999}}'
)


@pytest.mark.parametrize(
    "bad_line",
    [
        pytest.param(HUGE_EXPONENT_LINE, id="huge-exponent"),
        pytest.param(
            OVER_LONG_INT_LINE,
            id="over-long-integer",
            marks=pytest.mark.skipif(
                not hasattr(sys, "get_int_max_str_digits"), reason="interpreter has no int digit limit"
            ),
        ),
        pytest.param(DEEPLY_NESTED_LINE, id="deep-nesting"),
    ],
)
def test_pathological_but_parseable_line_exits_1_as_invalid_json(bad_line, tmp_path, capsys):
    # SPEC: Session reader — every malformed line raises the input error with "path:line: reason".
    exit_code, out, err, session = run_on_lines(tmp_path, capsys, bad_line)

    assert (exit_code, out, err.startswith(f"sjshowdown: {session}:1: invalid JSON: "), "Traceback" in err) == (
        1,
        "",
        True,
        False,
    )
