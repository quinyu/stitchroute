import itertools
import json

import pytest

from stitchroute.core import serialization
from stitchroute.core.errors import ProjectFormatError
from stitchroute.core.geometry import Diagonal, Point
from stitchroute.core.model import Colour, Ornament, Project, RouteSettings
from stitchroute.core.samples import demo_project
from support import two_colour_project

TINY_JSON = """\
{
  "format": "stitchroute.project",
  "version": 1,
  "name": "Tiny",
  "width": 3,
  "height": 2,
  "colours": [
    {"id": "c1", "name": "Red", "rgb": "#ff0000", "symbol": "X"},
    {"id": "c2", "name": "Blue", "rgb": "#0000ff", "symbol": ""}
  ],
  "cells": [
    {"x": 1, "y": 0, "colour": "c1"},
    {"x": 0, "y": 1, "colour": "c2"}
  ],
  "ornaments": [
    {"a": [1, 1], "b": [1, 2], "colour": "c2"},
    {"a": [2, 1], "b": [3, 2], "colour": "c1"}
  ],
  "route_settings": {
    "over_diagonal": "backslash",
    "orthogonal_step_cost": 1,
    "diagonal_step_cost": 3,
    "jump_cost_per_step": 4,
    "thread_break_cost": 24,
    "max_jump_steps": 3
  }
}
"""


def tiny_project() -> Project:
    project = Project(
        3, 2, name="Tiny", colours=[Colour("c1", "Red", "#FF0000", "X"), Colour("c2", "Blue", "#0000ff")]
    )
    project.set_cell(1, 0, "c1")
    project.set_cell(0, 1, "c2")
    project.add_ornament(Ornament(Point(3, 2), Point(2, 1), "c1"))
    project.add_ornament(Ornament(Point(1, 2), Point(1, 1), "c2"))
    return project


def test_golden_output():
    assert serialization.dumps(tiny_project()) == TINY_JSON


def test_golden_input():
    assert serialization.loads(TINY_JSON) == tiny_project()


@pytest.mark.parametrize("factory", [tiny_project, two_colour_project, demo_project])
def test_round_trip(factory):
    project = factory()
    text = serialization.dumps(project)
    loaded = serialization.loads(text)
    assert loaded == project
    assert serialization.dumps(loaded) == text


def test_round_trip_keeps_non_default_settings():
    project = tiny_project()
    project.route_settings = RouteSettings(
        over_diagonal=Diagonal.SLASH,
        orthogonal_step_cost=2,
        diagonal_step_cost=7,
        jump_cost_per_step=9,
        thread_break_cost=50,
        max_jump_steps=5,
    )
    assert serialization.loads(serialization.dumps(project)).route_settings == project.route_settings


def test_output_does_not_depend_on_edit_order():
    placements = [(0, 0, "c1"), (2, 0, "c2"), (1, 0, "c2"), (0, 1, "c1")]
    ornaments = [Ornament(Point(2, 0), Point(3, 0), "c1"), Ornament(Point(1, 1), Point(2, 2), "c2")]
    texts = set()
    for cell_order in itertools.permutations(placements):
        for ornament_order in itertools.permutations(ornaments):
            project = tiny_project()
            for x, y, colour in cell_order:
                project.set_cell(x, y, colour)
            for ornament in ornament_order:
                project.add_ornament(ornament)
            texts.add(serialization.dumps(project))
    assert len(texts) == 1


def test_save_and_load_file(tmp_path):
    path = tmp_path / "demo.stitchroute.json"
    serialization.save(demo_project(), path)
    assert serialization.load(path) == demo_project()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["demo.stitchroute.json"]  # no temp file left
    assert b"\r\n" not in path.read_bytes()


def test_unicode_symbol_round_trips(tmp_path):
    project = Project(2, 2, colours=[Colour("c", "Dot", "#123456", "●")])
    path = tmp_path / "p.json"
    serialization.save(project, path)
    assert serialization.load(path).colour("c").symbol == "●"


# -- strict loading ---------------------------------------------------------


def doc(**changes):
    data = json.loads(TINY_JSON)
    data.update(changes)
    return data


def problems_of(data) -> tuple[str, ...]:
    with pytest.raises(ProjectFormatError) as info:
        serialization.project_from_dict(data)
    return info.value.problems


@pytest.mark.parametrize(
    "text, fragment",
    [
        ("{not json", "invalid JSON"),
        ('{"format": 1, "format": 2}', "duplicate key 'format'"),
        (TINY_JSON.replace('"width": 3', '"width": NaN'), "NaN is not allowed"),
        ("[]", "expected an object"),
    ],
)
def test_loads_rejects_malformed_json(text, fragment):
    with pytest.raises(ProjectFormatError) as info:
        serialization.loads(text)
    assert any(fragment in p for p in info.value.problems), info.value.problems


def test_rejects_other_formats_and_versions():
    assert problems_of(doc(format="something.else")) == (
        "$.format: expected 'stitchroute.project', got the string 'something.else'",
    )
    (problem,) = problems_of(doc(version=2))
    assert "newer stitchroute" in problem
    assert problems_of(doc(version=0)) == ("$.version: unsupported format version 0",)


def test_rejects_unknown_and_missing_top_level_keys():
    data = doc(extra=1)
    del data["cells"]
    assert set(problems_of(data)) == {"$: missing key 'cells'", "$.extra: unknown key"}


def test_cells_cannot_carry_their_own_orientation():
    data = doc()
    data["cells"][0]["over_diagonal"] = "slash"
    assert problems_of(data) == ("$.cells[0].over_diagonal: unknown key",)


def test_over_diagonal_is_required_and_checked():
    data = doc()
    del data["route_settings"]["over_diagonal"]
    assert problems_of(data) == ("$.route_settings: missing key 'over_diagonal'",)
    data["route_settings"]["over_diagonal"] = "/"
    (problem,) = problems_of(data)
    assert problem.startswith("$.route_settings.over_diagonal: expected 'slash' or 'backslash'")


def test_omitted_cost_fields_take_defaults():
    data = doc(route_settings={"over_diagonal": "slash"})
    project = serialization.project_from_dict(data)
    assert project.route_settings == RouteSettings(over_diagonal=Diagonal.SLASH)


def test_settings_constraints_are_enforced_on_load():
    data = doc()
    data["route_settings"]["diagonal_step_cost"] = 1
    (problem,) = problems_of(data)
    assert problem.startswith("$.route_settings: diagonal_step_cost must be greater")


def test_reports_every_problem_with_its_path():
    data = doc()
    data["colours"].append({"id": "c3", "name": "Bad", "rgb": "red"})
    data["cells"] = [
        {"x": 0, "y": 0, "colour": "c9"},  # unknown colour
        {"x": True, "y": 0, "colour": "c1"},  # boolean is not an integer
        {"x": 3, "y": 0, "colour": "c1"},  # outside the grid
        {"x": 1, "y": 0, "colour": "c1"},
        {"x": 1, "y": 0, "colour": "c2"},  # duplicate
    ]
    data["ornaments"] = [
        {"a": [0, 0], "b": [2, 0], "colour": "c1"},  # two steps long
        {"a": [1, 0], "b": [2, 1], "colour": "c2"},  # repeats a leg of cross (1, 0)
        {"a": [0, 0], "b": [0], "colour": "c2"},  # malformed point
    ]
    problems = problems_of(data)
    paths = [p.split(":")[0] for p in problems]
    assert paths == [
        "$.colours[2]",
        "$.cells[0]",
        "$.cells[1].x",
        "$.cells[2]",
        "$.cells[4]",
        "$.ornaments[0]",
        "$.ornaments[1]",
        "$.ornaments[2].b",
    ]
    assert "not a single step" in problems[5]
    assert "duplicate cell (1, 0)" in problems[4]


def test_error_message_lists_problems():
    with pytest.raises(ProjectFormatError, match=r"invalid project file \(1 problem\)"):
        serialization.project_from_dict(doc(width=0))
