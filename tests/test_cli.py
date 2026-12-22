"""``python -m stitchroute.cli validate project.json`` and ``route project.json -o route.json``."""

import os
import subprocess
import sys
from pathlib import Path

import json

from stitchroute import cli
from stitchroute.core import serialization
from stitchroute.core.geometry import Hole
from stitchroute.core.model import Ornament, OrnamentKind, Project
from stitchroute.core.samples import demo_project
from stitchroute.routing import perfect, route_project
from support import RED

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
    assert cli.main(["route", "x.json"]) == 2  # -o is required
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


def one_colour_project() -> Project:
    project = Project(10, 8, name="Heart", colours=[RED])
    for x, y in ((1, 1), (2, 1), (4, 1), (5, 1), (1, 2), (2, 2), (3, 2), (4, 2), (5, 2), (2, 3), (3, 3), (4, 3), (3, 4)):
        project.set_cell(x, y, "red")
    project.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "red", Hole(3, 6), Hole(4, 6)))
    return project


def test_a_route_that_cannot_be_written_leaves_no_temporary_file(tmp_path, capsys):
    path, out_dir = tmp_path / "heart.json", tmp_path / "out"
    serialization.save(one_colour_project(), path)
    out_dir.mkdir()  # the output is a directory: writing it fails
    assert cli.main(["route", str(path), "-o", str(out_dir)]) == 2
    assert sorted(p.name for p in tmp_path.iterdir()) == ["heart.json", "out"]
    capsys.readouterr()


def test_route_writes_deterministic_json(tmp_path, capsys):
    path, out_path = tmp_path / "heart.json", tmp_path / "route.json"
    serialization.save(one_colour_project(), path)
    assert cli.main(["route", str(path), "-o", str(out_path)]) == 0
    out, err = capsys.readouterr()
    route = route_project(one_colour_project())
    text = out_path.read_text(encoding="utf-8")
    assert text == serialization.dumps_route(route)
    doc = json.loads(text)
    assert doc["format"] == "stitchroute.route" and doc["summary"]["steps"] == len(route.steps)
    assert set(doc["threads"][0]) >= {"colour", "cost_breakdown", "items"}
    assert out == (
        f"{out_path}: 1 colour(s), {len(route.threads)} thread(s), 27 front segments,"
        f" {doc['summary']['travel_steps']} travel steps, {len(route.steps)} steps,"
        f" backside cost {doc['summary']['backside_cost']}, 0 colour change(s) costing 0\n"
    )
    assert err == ""
    assert cli.main(["route", str(path), "--output", str(out_path)]) == 0
    assert out_path.read_text(encoding="utf-8") == text


def test_route_multi_colour_project(tmp_path, capsys):
    path, out_path = tmp_path / "demo.json", tmp_path / "route.json"
    serialization.save(demo_project(), path)
    assert cli.main(["route", str(path), "-o", str(out_path)]) == 0
    out, err = capsys.readouterr()
    route = route_project(demo_project())
    text = out_path.read_text(encoding="utf-8")
    assert text == serialization.dumps_route(route)
    summary = json.loads(text)["summary"]
    assert summary["present_colours"] == [c.id for c in demo_project().colours] == ["rose", "leaf", "gold"]
    assert (summary["colour_changes"], summary["colour_change_cost"], summary["colour_change_cost_total"]) == (2, 2, 4)
    assert out.startswith(f"{out_path}: 3 colour(s), {len(route.threads)} thread(s), 116 front segments,")
    assert out.endswith(", 2 colour change(s) costing 4\n")
    assert err == ""
    assert cli.main(["route", str(path), "-o", str(out_path)]) == 0
    assert out_path.read_text(encoding="utf-8") == text


def test_route_reports_a_routing_error(tmp_path, capsys, monkeypatch):
    path, out_path = tmp_path / "heart.json", tmp_path / "route.json"
    serialization.save(one_colour_project(), path)
    original = perfect.route_region
    monkeypatch.setattr(perfect, "route_region", lambda *a, **k: (lambda s: [s[0], s[-1], *s[1:-1]])(original(*a, **k)))
    assert cli.main(["route", str(path), "-o", str(out_path)]) == 1
    err = capsys.readouterr().err
    assert err.startswith(f"{path}: cannot route: ") and err.rstrip().endswith("[perfect_construction_failed]")
    assert not out_path.exists()


def test_route_rejects_an_invalid_project(tmp_path, capsys):
    text = serialization.dumps(one_colour_project()).replace('"symbol": "circle"', '"symbol": "X"')
    path = tmp_path / "bad.json"
    path.write_text(text, encoding="utf-8")
    assert cli.main(["route", str(path), "-o", str(tmp_path / "route.json")]) == 1
    assert capsys.readouterr().err.startswith(f"{path}: invalid")
    assert not (tmp_path / "route.json").exists()


def test_route_read_and_write_errors(tmp_path, capsys):
    assert cli.main(["route", str(tmp_path / "missing.json"), "-o", str(tmp_path / "route.json")]) == 2
    assert "cannot read" in capsys.readouterr().err
    path = tmp_path / "heart.json"
    serialization.save(one_colour_project(), path)
    assert cli.main(["route", str(path), "-o", str(tmp_path / "no-such-dir" / "route.json")]) == 2
    assert "cannot write" in capsys.readouterr().err


def test_route_warnings_do_not_change_the_exit_code(tmp_path, capsys, monkeypatch):
    project = Project(8, 8, colours=[RED])
    for k in range(3):
        project.set_cell(1 + k, 1 + k, "red")
    path = tmp_path / "chain.json"
    serialization.save(project, path)
    monkeypatch.setattr(perfect, "chain_link", lambda a, b, over: (perfect.over_corners(over)[0], perfect.under_corners(over)[0]))
    assert cli.main(["route", str(path), "-o", str(tmp_path / "route.json")]) == 0
    out, err = capsys.readouterr()
    assert err.startswith("warning: [perfect_fallback] block chain-dr-1-1:")
    assert "1 thread(s)" in out


def test_route_module_entry_point(tmp_path):
    path = tmp_path / "heart.json"
    serialization.save(one_colour_project(), path)
    env = dict(os.environ, PYTHONPATH=str(SRC))
    outputs = []
    for k in range(2):
        out_path = tmp_path / f"route{k}.json"
        run = subprocess.run(
            [sys.executable, "-m", "stitchroute.cli", "route", str(path), "-o", str(out_path)],
            env=env, capture_output=True, text=True,
        )
        assert run.returncode == 0, run.stderr
        outputs.append(out_path.read_bytes())
    assert outputs[0] == outputs[1]
