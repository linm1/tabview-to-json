"""Behaviour that used to live as prose in SKILL.md / agent.md, now enforced by extract.py."""
import json
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from tests.xlsx_build import write_xlsx

ROOT = Path(__file__).parent.parent


def run(*args, cwd=ROOT):
    return subprocess.run([sys.executable, "-m", "scripts", *map(str, args)],
                          cwd=cwd, capture_output=True, text=True, encoding="utf-8")


@pytest.fixture
def tracker(tmp_path):
    p = tmp_path / "t.xlsm"
    write_xlsx(p, {
        "_hidden": [["x"]],
        "Status": [
            ["Project:", "", "", "ABC"],
            [],
            ["Type", "Output Identifier", "Title", "QC Programmer(s)", "Notes"],
            ["T", "T-1", "Demo", "Mark Lin", "a"],
            ["T", "T-2", "AE", "Jane Doe", "b"],
        ],
    })
    return p


def test_invented_flags_are_rejected(tracker):
    for flag in ("--probe", "--sheet-info"):
        r = run(tracker, flag)
        assert r.returncode == 2 and "unrecognized arguments" in r.stderr


def test_raw_top_and_header_row_are_exclusive(tracker):
    r = run(tracker, "--raw-top", "5", "--header-row", "3")
    assert r.returncode == 2 and "not allowed with argument" in r.stderr


def test_view_requires_out(tracker):
    assert run(tracker, "--view").returncode == 3


@pytest.mark.parametrize("flag", [["--list-sheets"], ["--sheet", "_dummy_"]])
def test_sheet_discovery(tracker, flag):
    r = run(tracker, *flag)
    assert r.returncode == 0 and r.stdout.strip() == "Available sheets: _hidden, Status"


def test_unsupported_extension_is_rejected_clearly(tmp_path):
    p = tmp_path / "old.xls"
    p.write_bytes(b"\xd0\xcf\x11\xe0")
    r = run(p)
    assert r.returncode == 1 and "Save .xls files as .xlsx" in r.stderr


def test_probe_then_extract_by_index(tracker):
    probe = json.loads(run(tracker, "--sheet", "Status", "--raw-top", "5").stdout)
    header = next(row for row in probe if "Output Identifier" in row["_cells"])
    assert header["_row"] == 3
    r = run(tracker, "--sheet", "Status", "--header-row", header["_row"], "--cols", 1, 2,
            "--where", "'Mark Lin' in row.get('QC Programmer(s)', '')")
    assert json.loads(r.stdout) == [{"Output Identifier": "T-1", "Title": "Demo"}]


def test_powershell_escaped_quotes_are_repaired(tracker):
    r = run(tracker, "--sheet", "Status", "--header-row", 3, "--cols", 1,
            "--where", r"row.get(\'QC Programmer(s)\', \'\') == \'Jane Doe\'")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [{"Output Identifier": "T-2"}]


def test_between_fails_with_python_hint(tracker):
    r = run(tracker, "--sheet", "Status", "--header-row", 3, "--where", "Type BETWEEN 1 AND 2")
    assert r.returncode == 3 and "<= float(" in r.stderr


def test_non_identifier_column_hint(tracker):
    r = run(tracker, "--sheet", "Status", "--header-row", 3, "--where", "Title == 'AE' and Output == 1")
    assert r.returncode == 3 and "row.get(" in r.stderr


def test_unknown_cols_fail_with_index_list(tracker):
    r = run(tracker, "--sheet", "Status", "--header-row", 3, "--cols", "QC Programmer")
    assert r.returncode == 1 and "3='QC Programmer(s)'" in r.stderr


def test_no_header_detected_points_to_probe(tmp_path):
    p = tmp_path / "narrow.xlsx"
    write_xlsx(p, {"S": [["Report for study ABC with a long preamble sentence"], [], ["a", "b"], ["1", "2"]]})
    r = run(p)
    assert json.loads(r.stdout) == []
    assert "--raw-top 5" in r.stderr and "--header-row" in r.stderr


def test_csv_delimiter_is_sniffed(tmp_path):
    p = tmp_path / "semi.csv"
    p.write_text("a;b\n1;2\n", encoding="utf-8")
    assert json.loads(run(p).stdout) == [{"a": "1", "b": "2"}]


def test_busy_fixed_port_retries_on_free_port(tracker):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        r = run(tracker, "--sheet", "Status", "--header-row", 3, "--cols", 1, "--port", s.getsockname()[1])
    assert r.returncode == 0, r.stderr
    assert "retrying once on a free port" in r.stderr
