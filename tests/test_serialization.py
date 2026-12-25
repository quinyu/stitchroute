import dataclasses
import itertools
import json

import pytest

from stitchroute.core import serialization
from stitchroute.core.errors import ProjectFormatError, RouteFormatError
from stitchroute.core.geometry import Diagonal
from stitchroute.core.model import (
    Colour,
    Ornament,
    OrnamentKind,
    Project,
    Repeat,
    RepeatAxis,
    RepeatKind,
    RouteSettings,
    Stretch,
)
from stitchroute.core.samples import demo_project
from support import H, two_colour_project

DIAG, ORTHO = OrnamentKind.DIAGONAL, OrnamentKind.ORTHOGONAL

TINY_JSON = """\
{
  "format": "stitchroute.project",
  "schema_version": 5,
  "name": "Tiny",
  "width": 3,
  "height": 2,
  "fabric_count": 14,
  "colours": [
    {"id": "c1", "name": "Red", "rgb": "#ff0000", "symbol": "circle", "dmc_code": "321", "anchor_code": "47"},
    {"id": "c2", "name": "Blue", "rgb": "#0000ff", "symbol": "triangle_up", "dmc_code": null, "anchor_code": null}
  ],
  "cells": [
    {"x": 1, "y": 0, "colour": "c1"},
    {"x": 0, "y": 1, "colour": "c2"}
  ],
  "ornaments": [
    {"id": "o2", "kind": "orthogonal", "colour": "c2", "p1": [1, 1], "p2": [1, 2]},
    {"id": "o1", "kind": "diagonal", "colour": "c1", "p1": [2, 1], "p2": [3, 2]}
  ],
  "route_settings": {
    "over_diagonal": "backslash",
    "routing_mode": "perfect",
    "diagonal_penalty": 4,
    "long_jump_penalty": 1,
    "empty_cell_penalty": 1,
    "thread_break_cost": 10,
    "colour_change_cost": 2,
    "max_travel_length": null,
    "open_repeats": "unit_by_unit"
  },
  "symmetry": null,
  "repeats": [],
  "open_repeats": []
}
"""

#: The same project, as written by schema version 4, which had no open repeats: still read.
TINY_JSON_V4 = (
    TINY_JSON.replace('"schema_version": 5', '"schema_version": 4')
    .replace(',\n  "open_repeats": []', "")
    .replace(',\n    "open_repeats": "unit_by_unit"', "")
)
#: The same project, but for Anchor codes, as written by schema version 3, which had none: still read.
TINY_JSON_V3 = (
    TINY_JSON_V4.replace('"schema_version": 4', '"schema_version": 3')
    .replace(', "anchor_code": "47"', "")
    .replace(', "anchor_code": null', "")
)
#: The same, as written by schema version 2, which had no repeats either: still read.
TINY_JSON_V2 = TINY_JSON_V3.replace('"schema_version": 3', '"schema_version": 2').replace(',\n  "repeats": []', "")


def tiny_project() -> Project:
    project = Project(
        3,
        2,
        name="Tiny",
        colours=[
            Colour("c1", "Red", "#FF0000", "circle", "321", "47"),
            Colour("c2", "Blue", "#0000ff", "triangle_up"),
        ],
    )
    project.set_cell(1, 0, "c1")
    project.set_cell(0, 1, "c2")
    project.add_ornament(Ornament("o1", DIAG, "c1", H(3, 2), H(2, 1)))
    project.add_ornament(Ornament("o2", ORTHO, "c2", H(1, 2), H(1, 1)))
    return project


def test_golden_output():
    assert serialization.dumps(tiny_project()) == TINY_JSON


def test_golden_input():
    assert serialization.loads(TINY_JSON) == tiny_project()


def without_anchor_codes(project: Project) -> Project:
    for colour in project.colours:
        project.update_colour(dataclasses.replace(colour, anchor_code=None))
    return project


def test_schema_version_2_is_still_read_without_repeats():
    assert '"repeats"' not in TINY_JSON_V2 and '"schema_version": 2' in TINY_JSON_V2
    project = serialization.loads(TINY_JSON_V2)
    assert project == without_anchor_codes(tiny_project()) and project.repeats == ()
    assert '"schema_version": 5' in serialization.dumps(project)  # written back as version 5


def test_schema_version_3_is_still_read_without_anchor_codes():
    assert "anchor_code" not in TINY_JSON_V3 and '"repeats": []' in TINY_JSON_V3
    project = serialization.loads(TINY_JSON_V3)
    assert project == without_anchor_codes(tiny_project())
    written = serialization.dumps(project)
    assert '"schema_version": 5' in written and written.count('"anchor_code": null') == 2
    data = json.loads(TINY_JSON_V3)
    data["colours"][0]["anchor_code"] = "47"  # version 3 has no Anchor codes
    assert problems_of(data)[0] == "$.colours[0].anchor_code: unknown key"


def test_repeats_are_kept_one_per_line_and_read_back():
    project = tiny_project()
    project.repeats = [
        Repeat(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 1, 4, (0, 1), (0, 6)),
        Repeat(RepeatAxis.DOWN, RepeatKind.CLEAN, 0, 2, (0, 2), (0, 4)),
    ]
    text = serialization.dumps(project)
    assert (
        '  "repeats": [\n'
        '    {"axis": "across", "kind": "flipped", "start": 1, "end": 4, "band": [0, 1], "extent": [0, 6]},\n'
        '    {"axis": "down", "kind": "clean", "start": 0, "end": 2, "band": [0, 2], "extent": [0, 4]}\n'
        "  ],\n"
    ) in text
    again = serialization.loads(text)
    assert again == project and again.repeats == project.repeats


def test_repeats_are_read_strictly():
    data = doc()
    data["repeats"] = [
        {"axis": "sideways", "kind": "clean", "start": 0, "end": 2, "band": [0, 1], "extent": [0, 6]},
        {"axis": "across", "kind": "clean", "start": 1, "end": 4, "band": [0, 1], "extent": [0, 6]},
        {"axis": "across", "kind": "flipped", "start": 0, "end": 4, "band": [0, 1], "extent": [0, 8]},
        {"axis": "across", "kind": "flipped", "start": 0, "end": 4, "band": [0, 1]},
    ]
    problems = problems_of(data)
    assert problems[0].startswith("$.repeats[0].axis:")
    assert problems[1] == "$.repeats[1]: a clean repeat starts and ends on grid lines (even half-cell positions)"
    assert problems[2] == "$.repeats[3]: missing key 'extent'"
    assert problems[3].startswith("$.repeats: repeat Repeat(") and "does not fit the 3x2 grid" in problems[3]
    data = doc(schema_version=2)
    data["repeats"] = []
    del data["open_repeats"]
    assert problems_of(data) == ("$.repeats: schema version 2 has no repeats; write version 3 or later",)
    data = doc()
    del data["repeats"]
    assert problems_of(data) == ("$: missing key 'repeats' (schema version 5)",)
    data = doc(schema_version=3)
    del data["repeats"]
    assert problems_of(data) == (
        "$: missing key 'repeats' (schema version 3)",
        "$.open_repeats: schema version 3 has no open repeats; write version 5 or later",
    )


def test_schema_version_4_is_still_read_without_open_repeats():
    assert '"open_repeats"' not in TINY_JSON_V4 and '"schema_version": 4' in TINY_JSON_V4
    project = serialization.loads(TINY_JSON_V4)
    assert project == tiny_project() and project.stretches == ()
    assert serialization.dumps(project) == TINY_JSON  # written back as version 5


def test_open_repeats_are_kept_one_per_line_and_read_back():
    project = tiny_project()
    project.stretches = [
        Stretch(RepeatAxis.DOWN, RepeatKind.CLEAN, 0, 2, 5),
        Stretch(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 1, 4),
    ]
    assert [s.axis for s in project.stretches] == [RepeatAxis.ACROSS, RepeatAxis.DOWN]
    text = serialization.dumps(project)
    assert (
        '  "open_repeats": [\n'
        '    {"axis": "across", "kind": "flipped", "start": 1, "end": 4, "copies": 3},\n'
        '    {"axis": "down", "kind": "clean", "start": 0, "end": 2, "copies": 5}\n'
        "  ]\n}\n"
    ) in text
    again = serialization.loads(text)
    assert again == project and again.stretches == project.stretches


def test_open_repeats_are_read_strictly():
    data = doc()
    data["open_repeats"] = [
        {"axis": "sideways", "kind": "clean", "start": 0, "end": 2, "copies": 2},
        {"axis": "across", "kind": "clean", "start": 1, "end": 4, "copies": 2},
        {"axis": "across", "kind": "flipped", "start": 0, "end": 4, "copies": 0},
        {"axis": "across", "kind": "flipped", "start": 0, "end": 4},
        {"axis": "across", "kind": "flipped", "start": 0, "end": 4, "copies": 2, "band": [0, 1]},
    ]
    problems = problems_of(data)
    assert problems[0].startswith("$.open_repeats[0].axis:")
    assert problems[1] == "$.open_repeats[1]: a clean repeat starts and ends on grid lines (even half-cell positions)"
    assert problems[2] == "$.open_repeats[2]: an open repeat's part appears 1 to 999 times, not 0"
    assert problems[3] == "$.open_repeats[3]: missing key 'copies'"
    assert problems[4] == "$.open_repeats[4].band: unknown key"
    data["open_repeats"] = [
        {"axis": "across", "kind": "clean", "start": 0, "end": 2, "copies": 2},
        {"axis": "across", "kind": "clean", "start": 2, "end": 4, "copies": 2},
    ]
    assert problems_of(data) == ("$.open_repeats: at most one open repeat in each direction",)
    data["open_repeats"] = [{"axis": "across", "kind": "clean", "start": 0, "end": 8, "copies": 2}]
    (problem,) = problems_of(data)
    assert problem.startswith("$.open_repeats: open repeat Stretch(") and "does not fit the 3x2 grid" in problem
    data = doc(schema_version=4)
    data["open_repeats"] = []
    assert problems_of(data) == ("$.open_repeats: schema version 4 has no open repeats; write version 5 or later",)
    data = doc()
    del data["open_repeats"]
    assert problems_of(data) == ("$: missing key 'open_repeats' (schema version 5)",)


@pytest.mark.parametrize("factory", [tiny_project, two_colour_project, demo_project])
def test_round_trip(factory):
    project = factory()
    text = serialization.dumps(project)
    loaded = serialization.loads(text)
    assert loaded == project
    assert serialization.dumps(loaded) == text


def test_round_trip_keeps_new_fields_and_settings():
    project = tiny_project()
    project.fabric_count = 18
    project.route_settings = RouteSettings(
        over_diagonal=Diagonal.SLASH,
        diagonal_penalty=7,
        long_jump_penalty=2,
        empty_cell_penalty=0,
        thread_break_cost=25,
        colour_change_cost=5,
        max_travel_length=6,
    )
    loaded = serialization.loads(serialization.dumps(project))
    assert loaded.fabric_count == 18
    assert loaded.route_settings == project.route_settings
    assert loaded.colour("c1").dmc_code == "321"
    assert [(o.id, o.kind) for o in loaded.ornaments] == [("o2", ORTHO), ("o1", DIAG)]


def test_output_does_not_depend_on_edit_order():
    placements = [(0, 0, "c1"), (2, 0, "c2"), (1, 0, "c2"), (0, 1, "c1")]
    ornaments = [Ornament("o3", ORTHO, "c1", H(2, 0), H(3, 0)), Ornament("o4", DIAG, "c2", H(1, 1), H(2, 2))]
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


def test_non_utf8_file_is_a_format_error(tmp_path):
    path = tmp_path / "latin1.json"
    path.write_bytes(TINY_JSON.replace("Tiny", "Tïny").encode("latin-1"))
    with pytest.raises(ProjectFormatError, match="not UTF-8"):
        serialization.load(path)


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


def test_rejects_other_formats_and_schema_versions():
    assert problems_of(doc(format="something.else")) == (
        "$.format: expected 'stitchroute.project', got the string 'something.else'",
    )
    (problem,) = problems_of(doc(schema_version=8))
    assert "newer stitchroute" in problem and "this build reads versions 2, 3, 4, 5, 6 and 7" in problem
    assert problems_of(doc(schema_version=1)) == (
        "$.schema_version: unsupported schema version 1; this build reads versions 2, 3, 4, 5, 6 and 7",
    )
    data = doc(version=1)
    del data["schema_version"]
    assert set(problems_of(data)) == {"$: missing key 'schema_version'", "$.version: unknown key"}


def test_cells_cannot_carry_their_own_orientation():
    data = doc()
    data["cells"][0]["over_diagonal"] = "slash"
    assert problems_of(data) == ("$.cells[0].over_diagonal: unknown key",)


def test_over_diagonal_is_required_and_uses_names():
    data = doc()
    del data["route_settings"]["over_diagonal"]
    assert problems_of(data) == ("$.route_settings: missing key 'over_diagonal'",)
    data["route_settings"]["over_diagonal"] = "\\"
    (problem,) = problems_of(data)
    assert problem.startswith("$.route_settings.over_diagonal: expected 'slash' or 'backslash'")


def test_omitted_settings_fields_take_defaults():
    project = serialization.project_from_dict(doc(route_settings={"over_diagonal": "slash"}))
    assert project.route_settings == RouteSettings(over_diagonal=Diagonal.SLASH)


@pytest.mark.parametrize(
    "field, value, fragment",
    [
        ("routing_mode", "cross_first", "reserved and not implemented"),
        ("routing_mode", "fast", "expected 'perfect' or 'cross_first'"),
        ("diagonal_penalty", 0, "diagonal_penalty must be at least 1"),
        ("thread_break_cost", 2.5, "expected an integer"),
        ("max_travel_length", 0, "max_travel_length must be at least 1"),
        ("open_repeats", "sideways", "expected 'unit_by_unit' or 'out_and_back'"),
    ],
)
def test_settings_values_are_checked_on_load(field, value, fragment):
    data = doc()
    data["route_settings"][field] = value
    (problem,) = problems_of(data)
    assert fragment in problem and problem.startswith(f"$.route_settings.{field}: "), problem


@pytest.mark.parametrize("version", [2, 3, 4])
def test_route_settings_open_repeats_is_only_read_from_schema_version_5(version):
    data = doc(schema_version=version)
    del data["open_repeats"]
    if version == 2:
        del data["repeats"]
    if version < 4:
        for colour in data["colours"]:
            colour.pop("anchor_code", None)
    data["route_settings"]["open_repeats"] = "stencil_by_stencil"
    assert problems_of(data) == ("$.route_settings.open_repeats: unknown key",)


def test_every_key_out_of_place_for_the_version_is_reported():
    data = doc()
    del data["repeats"], data["open_repeats"]
    assert problems_of(data) == (
        "$: missing key 'repeats' (schema version 5)",
        "$: missing key 'open_repeats' (schema version 5)",
    )


def test_deeply_nested_json_is_a_format_error_not_a_crash():
    text = "[" * 200_000 + "]" * 200_000
    with pytest.raises(ProjectFormatError, match="nested too deeply"):
        serialization.loads(text)
    with pytest.raises(RouteFormatError, match="nested too deeply"):
        serialization.loads_route(text)


@pytest.mark.parametrize("where", ["name", "colour"])
def test_text_that_cannot_be_saved_is_refused_on_load(where):
    text = TINY_JSON.replace('"Tiny"', '"\\ud800"') if where == "name" else TINY_JSON.replace('"Red"', '"R\\udfffd"')
    assert text != TINY_JSON
    with pytest.raises(ProjectFormatError, match="must be valid Unicode text"):
        serialization.loads(text)


def test_a_failed_save_leaves_no_temporary_file(tmp_path):
    target = tmp_path / "taken"
    target.mkdir()  # a directory where the file should go: the last step, the rename, fails
    with pytest.raises(OSError):
        serialization.save(demo_project(), target)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["taken"]


def test_symmetry_is_reserved():
    (problem,) = problems_of(doc(symmetry={"bands": []}))
    assert problem.startswith("$.symmetry: is reserved and must be null")


def test_dmc_and_anchor_codes_are_optional_on_load():
    data = doc()
    del data["colours"][1]["dmc_code"]
    del data["colours"][1]["anchor_code"]
    assert serialization.project_from_dict(data) == tiny_project()
    data["colours"][0]["anchor_code"] = " 47"
    problem = problems_of(data)[0]  # then the cells and ornaments of the colour refused
    assert problem == "$.colours[0]: colour anchor_code ' 47' must be 1-16 characters without surrounding spaces"


def test_reports_every_item_problem_with_its_path():
    data = doc()
    data["colours"].append({"id": "c3", "name": "Bad", "rgb": "#123456", "symbol": "X"})
    data["cells"] = [
        {"x": 0, "y": 0, "colour": "c9"},
        {"x": True, "y": 0, "colour": "c1"},
        {"x": 3, "y": 0, "colour": "c1"},
        {"x": 1, "y": 0, "colour": "c1"},
        {"x": 1, "y": 0, "colour": "c2"},
    ]
    data["ornaments"] = [
        {"id": "a", "kind": "orthogonal", "colour": "c1", "p1": [0, 0], "p2": [2, 0]},
        {"id": "b", "kind": "diagonal", "colour": "c2", "p1": [1, 0], "p2": [2, 1]},
        {"id": "c", "kind": "diagonal", "colour": "c2", "p1": [0, 0], "p2": [0, 1]},
        {"id": "d", "kind": "orthogonal", "colour": "c2", "p1": [2, 0], "p2": [3, 0]},
        {"id": "e", "kind": "orthogonal", "colour": "c1", "p1": [3, 0], "p2": [2, 0]},
        {"id": "d", "kind": "orthogonal", "colour": "c2", "p1": [0, 2], "p2": [1, 2]},
        {"id": "f", "kind": "curved", "colour": "c2", "p1": [0, 0], "p2": [0]},
    ]
    problems = problems_of(data)
    assert [p.split(":")[0] for p in problems] == [
        "$.colours[2]",
        "$.cells[0]",
        "$.cells[1].x",
        "$.cells[2]",
        "$.cells[4]",
        "$.ornaments[0]",
        "$.ornaments[1]",
        "$.ornaments[2]",
        "$.ornaments[4]",
        "$.ornaments[5]",
        "$.ornaments[6].kind",
        "$.ornaments[6].p2",
    ]
    text = "\n".join(problems)
    assert "symbol 'X' is not a chart shape" in problems[0]
    assert "duplicate cell (1, 0)" in problems[4]
    assert "not a single step" in problems[5]
    assert "has a full cross" in problems[6]
    assert "declared diagonal" in problems[7]
    assert "repeats ornament d" in problems[8]
    assert "already used" in problems[9]
    assert "expected 'diagonal' or 'orthogonal'" in text


def test_project_level_problem_is_reported():
    with pytest.raises(ProjectFormatError, match=r"invalid project file \(1 problem\)") as info:
        serialization.project_from_dict(doc(fabric_count=0))
    assert info.value.problems == ("$.fabric_count: fabric_count must be positive, got 0",)
    assert problems_of(doc(width=0)) == ("$.width: project width must be between 1 and 2000 cells, got 0",)
    assert problems_of(doc(height=2001)) == ("$.height: project height must be between 1 and 2000 cells, got 2001",)
