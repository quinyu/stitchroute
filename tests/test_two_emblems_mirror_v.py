"""The ``two_emblems_mirror_v`` fixture: two slavic_emblem knots side by side, the second mirrored, two columns apart.

The grid is composed from ``slavic_emblem.txt`` by ``tools/make_two_emblems_mirror_v.py``
and committed; the JSON is generated from it with the serializer. The knot is
its own mirror image, so the two copies are identical and also a translation pair.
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
TEXT = FIXTURES / "two_emblems_mirror_v.txt"
JSON = FIXTURES / "two_emblems_mirror_v.json"

tool = load_fixture_tool("two_emblems_mirror_v")

#: Golden count: twice the emblem's 951 black cells.
BLACK_CELLS = 1902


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
    assert all(len(line) == 84 for line in lines)
    assert set("".join(lines)) == {".", "B"}
    assert tool.parse_grid(text) == lines


def test_text_is_composed_from_the_emblem(text):
    assert text == tool.compose()
    emblem = (FIXTURES / "slavic_emblem.txt").read_text(encoding="utf-8").splitlines()
    for row, line in zip(emblem, text.splitlines(), strict=True):
        assert line[:41] == row
        assert line[41:43] == ".."  # the two-column gap
        assert line[43:] == row[::-1]  # the second emblem is the mirror image of the first
        assert line[43:] == row  # ... which, for this knot, is the knot itself


def test_json_is_generated_from_the_text_by_the_serializer():
    assert JSON.read_text(encoding="utf-8") == tool.generate()


def test_round_trip_reconstructs_the_text_exactly(text, project):
    assert "\n".join(tool.grid_of(project)) + "\n" == text


def test_cell_count(text, project):
    assert len(project.cells) == text.count("B") == BLACK_CELLS


def test_palette_settings_and_empty_fields(project):
    assert [(c.id, c.rgb, c.symbol) for c in project.colours] == [("black", "#202020", "square")]
    assert project.name == "two_emblems_mirror_v"
    assert (project.width, project.height, project.fabric_count) == (84, 55, 14)
    assert project.route_settings == RouteSettings()
    assert project.ornaments == ()
    assert json.loads(JSON.read_text(encoding="utf-8"))["symmetry"] is None


# -- routing -------------------------------------------------------------------------


def test_route_is_valid_with_one_thread_per_knot(project, route):
    assert validate_route(project, route) == ()
    assert check_compiled(route) == ()
    assert route.present_colours == ("black",)
    assert [t.colour_id for t in route.threads] == ["black", "black"]
    for thread in route.threads:
        assert {i.colour_id for i in thread.items if isinstance(i, Segment)} == {"black"}
    breaks = [d.message for d in route.diagnostics if d.code == "thread_break"]
    assert breaks == [
        "thread 1 (black) starts at (61, 0) (block solid-60-0) instead of travelling from (17, 0):"
        " the cheapest travel costs more than thread_break_cost (10)"
    ]


def test_no_diagonal_backside_move_inside_either_knot(project, route):
    regions = moves_inside_regions(project, route)
    assert list(regions) == ["solid-17-0", "solid-60-0"]
    for moves in regions.values():
        assert all(m.length == 1 and step_kind(m.p1, m.p2) is StepKind.ORTHOGONAL for m in moves)


def test_symmetry_detection(project, route):
    """What the detector reports: the translation between the knots, both mirrors of the pair and the half turn.

    Axes are ``(a, b, c)`` for ``a * x + b * y = c`` in hole coordinates:
    ``mirror_v`` is ``x = 42``, the middle of the gap; ``mirror_h`` is
    ``y = 27.5``; the half turn's centre is ``(42, 27.5)``. The translation is
    the product of the pair's mirror and each knot's own mirror, so it is the
    composite translation and the repeat is front-back.
    """
    info = detect_symmetry(project)
    assert info == route.symmetry.info

    def summary(generators):
        return [(g.id, g.orientation_sign, g.axis) for g in generators]

    assert summary(info.global_generators) == [
        ("translate_43_0", 1, None),
        ("rot180_84_55_2", 1, (84, 55, 2)),
        ("mirror_v_1_0_42", -1, (1, 0, 42)),
        ("mirror_h_0_2_55", -1, (0, 2, 55)),
    ]
    (band,) = info.bands
    assert (band.band_id, band.y_range) == ("band_0", (0, 55))
    assert summary(band.primitive_generators) == [
        ("translate_43_0", 1, None),
        ("mirror_v_1_0_42", -1, (1, 0, 42)),
        ("mirror_h_0_2_55", -1, (0, 2, 55)),
    ]
    assert [g.id for g in band.route_copy_generators] == ["translate_43_0", "rot180_84_55_2"]
    assert [g.id for g in band.re_solve_generators] == ["mirror_v_1_0_42", "mirror_h_0_2_55"]
    assert band.composite_translation is not None and band.composite_translation.id == "translate_43_0"
    assert band.motif_repeat_type.value == "front_back"
    assert band.self_symmetric_components == ("solid-17-0", "solid-60-0")


def test_the_second_knot_is_copied_by_the_translation_not_across_the_mirror(route):
    assert route.symmetry.copied_blocks == ("solid-60-0",)
    assert route.symmetry.re_solved_blocks == ()
    assert [d.message for d in route.diagnostics if d.code == "symmetry_copied"] == [
        "block solid-17-0 (black): route copied to 1 block(s): solid-60-0 by translate_43_0"
    ]
    first, second = route.threads
    def stitches(thread, dx=0):
        return [
            ((i.cell[0] + dx, i.cell[1]), i.role, (i.p1.x + dx, i.p1.y), (i.p2.x + dx, i.p2.y))
            for i in thread.items
            if isinstance(i, Segment)
        ]

    assert stitches(first, 43) == stitches(second)  # the same stitches in the same order, 43 columns on


def test_routing_is_deterministic():
    first = route_project(serialization.load(JSON))
    second = route_project(serialization.load(JSON))
    assert dumps_route(first) == dumps_route(second)
