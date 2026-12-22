"""The ``slavic_emblem`` fixture: a single-colour interlaced knot, symmetric under both mirrors.

``fixtures/slavic_emblem.txt`` is the source of truth, read cell by cell from
a scanned chart; ``slavic_emblem.json`` is generated from it by
``tools/make_slavic_emblem.py`` with the serializer. The chart's white circle
in the centre cell only marks the centre of symmetry: that cell is black.
"""

import json
from pathlib import Path

import pytest
from support import load_fixture_tool, moves_inside_regions

from stitchroute.core import serialization
from stitchroute.core.geometry import StepKind, step_kind
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import RouteSettings, Segment
from stitchroute.core.serialization import dumps_route
from stitchroute.routing import detect_symmetry, route_project
from stitchroute.routing.compile import check_compiled

FIXTURES = Path(__file__).resolve().parent / "fixtures"
TEXT = FIXTURES / "slavic_emblem.txt"
JSON = FIXTURES / "slavic_emblem.json"

tool = load_fixture_tool("slavic_emblem")

#: Golden count, derived once from the text grid (the centre marker included).
BLACK_CELLS = 951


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
    assert len(lines) == 55
    assert all(len(line) == 41 for line in lines)
    assert set("".join(lines)) == {".", "B"}
    assert tool.parse_grid(text) == lines


def test_the_generator_refuses_a_second_colour(text):
    with pytest.raises(ValueError, match="row 1 has 'R'; only '.' and 'B' are allowed"):
        tool.parse_grid("R" + text[1:])


def test_json_is_generated_from_the_text_by_the_serializer():
    assert JSON.read_text(encoding="utf-8") == tool.generate()


def test_round_trip_reconstructs_the_text_exactly(text, project):
    assert "\n".join(tool.grid_of(project)) + "\n" == text


def test_cell_count_and_the_centre_marker(text, project):
    assert len(project.cells) == text.count("B") == BLACK_CELLS
    x, y = tool.CENTRE
    rows = text.splitlines()
    assert rows[y][x] == "B"  # the chart's symmetry marker is stitched in black
    assert all(rows[y + dy][x + dx] == "B" for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)))


def test_the_grid_itself_has_both_mirrors(text):
    rows = text.splitlines()
    assert rows == rows[::-1]
    assert all(row == row[::-1] for row in rows)


def test_palette_settings_and_empty_fields(project):
    assert [(c.id, c.rgb, c.symbol) for c in project.colours] == [("black", "#202020", "square")]
    assert project.name == "slavic_emblem"
    assert (project.width, project.height, project.fabric_count) == (41, 55, 14)
    assert project.route_settings == RouteSettings()
    assert project.ornaments == ()
    assert json.loads(JSON.read_text(encoding="utf-8"))["symmetry"] is None


# -- routing -------------------------------------------------------------------------


def test_route_is_valid_with_one_thread(project, route):
    assert validate_route(project, route) == ()
    assert check_compiled(route) == ()
    assert route.present_colours == ("black",)
    assert [t.colour_id for t in route.threads] == ["black"]
    assert {i.colour_id for i in route.threads[0].items if isinstance(i, Segment)} == {"black"}
    assert not [d for d in route.diagnostics if d.code == "thread_break"]


def test_no_diagonal_backside_move_inside_the_knot(project, route):
    regions = moves_inside_regions(project, route)
    assert list(regions) == ["solid-17-0"]  # the whole knot is one 4-connected region
    for moves in regions.values():
        assert all(m.length == 1 and step_kind(m.p1, m.p2) is StepKind.ORTHOGONAL for m in moves)


def test_symmetry_detection(project, route):
    """What the detector reports: both mirrors (-1) and their product, the half turn (+1), and no translation.

    Axes are ``(a, b, c)`` for ``a * x + b * y = c`` in hole coordinates; the
    half turn's ``(41, 55, 2)`` is the centre (20.5, 27.5), the middle of the
    marked cell (20, 27).
    """
    info = detect_symmetry(project)
    assert info == route.symmetry.info

    def summary(generators):
        return [(g.id, g.orientation_sign, g.axis) for g in generators]

    assert summary(info.global_generators) == [
        ("rot180_41_55_2", 1, (41, 55, 2)),
        ("mirror_v_2_0_41", -1, (2, 0, 41)),
        ("mirror_h_0_2_55", -1, (0, 2, 55)),
    ]
    (band,) = info.bands
    assert (band.band_id, band.y_range) == ("band_0", (0, 55))
    assert summary(band.primitive_generators) == [
        ("mirror_v_2_0_41", -1, (2, 0, 41)),
        ("mirror_h_0_2_55", -1, (0, 2, 55)),
    ]
    assert [g.id for g in band.route_copy_generators] == ["rot180_41_55_2"]
    assert [g.id for g in band.re_solve_generators] == ["mirror_v_2_0_41", "mirror_h_0_2_55"]
    assert band.composite_translation is None
    assert band.motif_repeat_type.value == "front_front"
    assert band.self_symmetric_components == ("solid-17-0",)
    every = [*info.global_generators, *band.primitive_generators, *band.route_copy_generators, *band.re_solve_generators]
    assert not [g for g in every if g.kind.value == "translate"]
    # One block maps onto itself, so nothing is copied or re-solved.
    assert route.symmetry.copied_blocks == () and route.symmetry.re_solved_blocks == ()


def test_routing_is_deterministic():
    first = route_project(serialization.load(JSON))
    second = route_project(serialization.load(JSON))
    assert dumps_route(first) == dumps_route(second)
