"""``python -m stitchroute.cli validate project.json``."""

import os
import subprocess
import sys
from pathlib import Path

from stitchroute import cli
from stitchroute.core import serialization
from stitchroute.core.samples import demo_project

SRC = Path(__file__).resolve().parents[1] / "src"


def test_valid_project(tmp_path, capsys):
    path = tmp_path / "demo.json"
    serialization.save(demo_project(), path)
    assert cli.main(["validate", str(path)]) == 0
    out, err = capsys.readouterr()
    assert out == (
        f"{path}: valid: 8x8 cells at 14 stitches per inch, 3 colours, 52 full crosses,"
        " 12 ornaments, over-diagonal backslash (\\)\n"
    )
    assert err == ""


def test_invalid_project_lists_every_problem(tmp_path, capsys):
    text = serialization.dumps(demo_project())
    text = text.replace('"symbol": "circle"', '"symbol": "X"').replace('"p2": [7, 7]', '"p2": [8, 8]')
    path = tmp_path / "bad.json"
    path.write_text(text, encoding="utf-8")
    assert cli.main(["validate", str(path)]) == 1
    out, err = capsys.readouterr()
    lines = err.splitlines()
    assert out == ""
    assert lines[0] == f"{path}: invalid"
    assert any(line.startswith("  $.colours[0]: colour symbol 'X'") for line in lines)
    assert any(line.startswith("  $.ornaments[11]: ornament o12") and "not a single step" in line for line in lines)


def test_unreadable_file_and_usage_errors(tmp_path, capsys):
    assert cli.main(["validate", str(tmp_path / "missing.json")]) == 2
    assert "cannot read" in capsys.readouterr().err
    assert cli.main([]) == 2
    assert cli.main(["route", "x.json"]) == 2  # not a command yet
    assert cli.main(["--help"]) == 0
    assert "validate" in capsys.readouterr().out


def test_module_entry_point(tmp_path):
    path = tmp_path / "demo.json"
    serialization.save(demo_project(), path)
    env = dict(os.environ, PYTHONPATH=str(SRC))
    runs = [
        subprocess.run([sys.executable, "-m", "stitchroute.cli", "validate", str(path)], env=env, capture_output=True, text=True)
        for _ in range(2)
    ]
    assert [r.returncode for r in runs] == [0, 0]
    assert runs[0].stdout == runs[1].stdout and "valid" in runs[0].stdout
