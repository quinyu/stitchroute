"""The ``green_apple`` fixture: a green apple with a dark green leaf and a brown stem, without exact symmetry.

``fixtures/green_apple.txt`` is the source of truth, read cell by cell from a
scanned chart; ``green_apple.json`` is generated from it by
``tools/make_green_apple.py`` with the serializer.
"""

import json
from pathlib import Path

import pytest
from support import load_fixture_tool, moves_inside_regions

from stitchroute.core import serialization
from stitchroute.core.geometry import StepKind, step_kind
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import RouteSettings, Segment
from stitchroute.core.route import BacksideMove
from stitchroute.core.serialization import dumps_route
from stitchroute.routing import detect_symmetry, route_project
from stitchroute.routing.compile import check_compiled

FIXTURES = Path(__file__).resolve().parent / "fixtures"
TEXT = FIXTURES / "green_apple.txt"
JSON = FIXTURES / "green_apple.json"

tool = load_fixture_tool("green_apple")

#: Golden counts, derived once from the text grid.
COUNTS = {"green": 382, "dark_green": 43, "brown": 20}


@pytest.fixture(scope="module")
def text():
    return TEXT.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def project():
    return serialization.load(JSON)


@pytest.fixture(scope="module")
def route(project):
    return route_project(project)


# -- the text grid and the generated JSON ------------------------------------------


def test_text_file_parses(text):
    lines = text.splitlines()
    assert len(lines) == 27
    assert all(len(line) == 23 for line in lines)
    assert set("".join(lines)) == {".", "G", "D", "B"}
    assert tool.parse_grid(text) == lines


def test_the_generator_refuses_an_unknown_colour(text):
    with pytest.raises(ValueError, match="row 1 has 'R'; only '.', 'B', 'D' and 'G' are allowed"):
        tool.parse_grid("R" + text[1:])


def test_json_is_generated_from_the_text_by_the_serializer():
    assert JSON.read_text(encoding="utf-8") == tool.generate()


def test_round_trip_reconstructs_the_text_exactly(text, project):
    assert "\n".join(tool.grid_of(project)) + "\n" == text


def test_cell_counts_per_colour(text, project):
    counts = {c.id: sum(cell.colour_id == c.id for cell in project.cells) for c in project.colours}
    assert counts == COUNTS
    assert {"green": text.count("G"), "dark_green": text.count("D"), "brown": text.count("B")} == COUNTS


def test_palette_settings_and_empty_fields(project):
    assert [(c.id, c.rgb, c.symbol) for c in project.colours] == [
        ("green", "#469408", "circle"),
        ("dark_green", "#1b430a", "diamond"),
        ("brown", "#6e2f0c", "square"),
    ]
    assert project.name == "green_apple"
    assert (project.width, project.height, project.fabric_count) == (23, 27, 14)
    assert project.route_settings == RouteSettings()
    assert project.ornaments == ()
    assert json.loads(JSON.read_text(encoding="utf-8"))["symmetry"] is None


def test_the_apple_is_nearly_but_not_exactly_symmetric(text):
    """From the stem's foot (row 8, on column 11) down, every row is its own mirror image; the rows above are not.

    The leaf, the stem and the dip beside it lean to one side, so no mirror
    holds for the whole pattern or for any colour layer.
    """
    rows = text.splitlines()
    assert all(row == row[::-1] for row in rows[8:])
    assert [y for y, row in enumerate(rows) if row != row[::-1]] == list(range(8))


# -- routing -------------------------------------------------------------------------


def test_route_is_valid_with_one_thread_per_colour(project, route):
    assert validate_route(project, route) == ()
    assert check_compiled(route) == ()
    assert route.present_colours == ("green", "dark_green", "brown")
    assert [t.colour_id for t in route.threads] == ["green", "dark_green", "brown"]
    for thread in route.threads:
        assert {i.colour_id for i in thread.items if isinstance(i, Segment)} == {thread.colour_id}
    assert not [d for d in route.diagnostics if d.code == "thread_break"]


def test_every_backside_move_is_one_orthogonal_step(project, route):
    """Each colour is one 4-connected region, stitched perfectly: no diagonal move anywhere on the back."""
    regions = moves_inside_regions(project, route)
    assert list(regions) == ["solid-5-7", "solid-5-0", "solid-13-1"]  # apple, leaf, stem
    moves = [i for t in route.threads for i in t.items if isinstance(i, BacksideMove)]
    assert sum(map(len, regions.values())) == len(moves)
    assert all(m.length == 1 and step_kind(m.p1, m.p2) is StepKind.ORTHOGONAL for m in moves)


def test_symmetry_detection_reports_nothing(project, route):
    """No generator for the whole pattern, its band or any colour layer, so nothing is copied."""
    info = detect_symmetry(project)
    assert info == route.symmetry.info
    assert info.global_generators == ()
    (band,) = info.bands
    assert (band.band_id, band.y_range) == ("band_0", (0, 27))
    assert band.primitive_generators == band.route_copy_generators == band.re_solve_generators == ()
    assert band.composite_translation is None
    assert band.self_symmetric_components == ()
    assert route.symmetry.copied_blocks == () and route.symmetry.re_solved_blocks == ()


def test_routing_is_deterministic():
    first = route_project(serialization.load(JSON))
    second = route_project(serialization.load(JSON))
    assert dumps_route(first) == dumps_route(second)
