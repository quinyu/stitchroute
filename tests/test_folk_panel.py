"""The ``folk_panel`` fixture: a red and black panel of three outlined lobes between four eight-pointed stars.

``fixtures/folk_panel.txt`` is the source of truth, read from a rendered
picture of the stitches; ``folk_panel.json`` is generated from it by
``tools/make_folk_panel.py`` with the serializer. The whole pattern has a half
turn about its centre and no mirror: the chiral motif of the middle lobe has
only the half turn. The black layer alone has both mirrors.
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
TEXT = FIXTURES / "folk_panel.txt"
JSON = FIXTURES / "folk_panel.json"

tool = load_fixture_tool("folk_panel")

#: Golden counts, derived once from the text grid.
COUNTS = {"red": 2043, "black": 1094}


@pytest.fixture(scope="module")
def rows():
    return TEXT.read_text(encoding="utf-8").splitlines()


@pytest.fixture(scope="module")
def project():
    return serialization.load(JSON)


@pytest.fixture(scope="module")
def route(project):
    return route_project(project)


def differences(rows, image):
    """The cells whose character differs from that of their image under ``image(x, y)``."""
    return {
        (x, y)
        for y, row in enumerate(rows)
        for x, c in enumerate(row)
        if rows[image(x, y)[1]][image(x, y)[0]] != c
    }


# -- the text grid and the generated JSON ------------------------------------------


def test_text_file_parses(rows):
    assert len(rows) == 75
    assert all(len(row) == 135 for row in rows)
    assert set("".join(rows)) == {".", "R", "K"}
    assert tool.parse_grid(TEXT.read_text(encoding="utf-8")) == rows


def test_the_generator_refuses_an_unknown_colour():
    text = TEXT.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="row 1 has 'B'; only '.', 'K' and 'R' are allowed"):
        tool.parse_grid("B" + text[1:])


def test_json_is_generated_from_the_text_by_the_serializer():
    assert JSON.read_text(encoding="utf-8") == tool.generate()


def test_round_trip_reconstructs_the_text_exactly(rows, project):
    assert tool.grid_of(project) == rows


def test_cell_counts_per_colour(rows, project):
    counts = {c.id: sum(cell.colour_id == c.id for cell in project.cells) for c in project.colours}
    assert counts == COUNTS
    text = "".join(rows)
    assert {"red": text.count("R"), "black": text.count("K")} == COUNTS


def test_palette_settings_and_empty_fields(project):
    assert [(c.id, c.name, c.rgb, c.symbol) for c in project.colours] == [
        ("red", "Red", "#d1454c", "circle"),
        ("black", "Black", "#353434", "square"),
    ]
    assert project.name == "folk_panel"
    assert (project.width, project.height, project.fabric_count) == (135, 75, 14)
    assert project.route_settings == RouteSettings()
    assert project.ornaments == ()
    assert json.loads(JSON.read_text(encoding="utf-8"))["symmetry"] is None


def test_the_grid_has_a_half_turn_and_mirrors_everywhere_but_the_middle_motif(rows):
    """The ink is centred on the canvas. A half turn maps the grid onto itself; each mirror fails on the same
    96 cells, all inside the middle lobe's chiral motif (columns 56 to 78, rows 26 to 48)."""
    w, h = 135, 75
    assert differences(rows, lambda x, y: (w - 1 - x, h - 1 - y)) == set()
    left_right = differences(rows, lambda x, y: (w - 1 - x, y))
    top_bottom = differences(rows, lambda x, y: (x, h - 1 - y))
    assert len(left_right) == len(top_bottom) == 96
    for cells in (left_right, top_bottom):
        assert all(56 <= x <= 78 and 26 <= y <= 48 for x, y in cells)
    black = ["".join(c if c == "K" else "." for c in row) for row in rows]
    assert differences(black, lambda x, y: (w - 1 - x, y)) == differences(black, lambda x, y: (x, h - 1 - y)) == set()


# -- symmetry and routing -------------------------------------------------------------


def test_symmetry_detection_finds_the_half_turn_and_the_black_mirrors(project, route):
    """The half turn is copied; the black layer's mirrors (orientation sign -1) relate blocks that are re-solved."""
    info = detect_symmetry(project)
    assert info == route.symmetry.info
    assert [g.id for g in info.global_generators] == ["rot180_135_75_2"]
    (band,) = info.bands
    assert (band.band_id, band.y_range) == ("band_0", (1, 74))
    assert [g.id for g in band.primitive_generators] == ["rot180_135_75_2"]
    assert [g.id for g in band.route_copy_generators] == ["rot180_135_75_2"]
    assert [(g.id, g.orientation_sign) for g in band.re_solve_generators] == [
        ("mirror_v_2_0_135@black", -1),
        ("mirror_h_0_2_75@black", -1),
    ]
    assert band.composite_translation is None
    assert route.symmetry.copied_blocks and route.symmetry.re_solved_blocks


def test_route_is_valid_and_perfect_inside_every_block(project, route):
    assert validate_route(project, route) == ()
    assert check_compiled(route) == ()
    assert route.present_colours == ("red", "black")
    for thread in route.threads:
        assert {i.colour_id for i in thread.items if isinstance(i, Segment)} == {thread.colour_id}
    inside = [m for moves in moves_inside_regions(project, route).values() for m in moves]
    assert inside and all(m.length == 1 and step_kind(m.p1, m.p2) is StepKind.ORTHOGONAL for m in inside)


def test_each_corner_star_is_worked_in_one_stretch_of_threads(route):
    """Most motifs are a thread break apart; the threads still finish one star before moving on (amendment 8)."""
    stars = [(0, 27, 0, 26), (107, 134, 0, 26), (0, 27, 48, 74), (107, 134, 48, 74)]
    for colour in ("red", "black"):
        threads = [t for t in route.threads if t.colour_id == colour]
        for x0, x1, y0, y1 in stars:
            inside = [
                k
                for k, t in enumerate(threads)
                if all(x0 <= s.cell[0] <= x1 and y0 <= s.cell[1] <= y1 for s in t.items if isinstance(s, Segment))
            ]
            assert inside and inside == list(range(inside[0], inside[-1] + 1)), (colour, x0, y0)


def test_the_diamond_rings_have_no_seam_warnings(route):
    """Each small ring is three diagonal chains; copied by the half turn, they keep alternating directions."""
    seams = [d.message for d in route.diagnostics if d.code == "symmetry_seam_nonunit"]
    assert not [m for m in seams if m.count("block chain-dr-") == 2]
    assert len(seams) == 7


def test_no_thread_is_left_over_far_away(route):
    """Moving single threads to where they fit (amendment 9): no thread starts more than 49 cells from the last
    one's end; nearest first alone left one 143 cells away. Eight threads more now join their neighbours by travel."""
    jumps = []
    for a, b in zip(route.threads, route.threads[1:]):
        if a.colour_id == b.colour_id:
            end = [s for s in a.items if isinstance(s, Segment)][-1].p2
            start = next(s for s in b.items if isinstance(s, Segment)).p1
            jumps.append(abs(start.x - end.x) + abs(start.y - end.y))
    assert max(jumps) == 49
    assert len(route.threads) == 68


def test_routing_is_deterministic():
    first = route_project(serialization.load(JSON))
    second = route_project(serialization.load(JSON))
    assert dumps_route(first) == dumps_route(second)
