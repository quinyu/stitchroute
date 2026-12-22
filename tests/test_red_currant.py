"""The ``red_currant`` fixture: a sprig of red currants under two leaves, four colours, all full crosses.

``fixtures/red_currant.txt`` is the source of truth, read cell by cell from a
scanned chart; ``red_currant.json`` is generated from it by
``tools/make_red_currant.py`` with the serializer. The leaf veins, like the
stems, are light green full crosses; in the scan they look dotted only through
compression.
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
TEXT = FIXTURES / "red_currant.txt"
JSON = FIXTURES / "red_currant.json"

tool = load_fixture_tool("red_currant")

#: Golden counts, derived once from the text grid.
COUNTS = {"red": 182, "light_green": 51, "dark_green": 139, "brown": 10}
CHARACTERS = {"red": "R", "light_green": "L", "dark_green": "D", "brown": "B"}


@pytest.fixture(scope="module")
def text():
    return TEXT.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def rows(text):
    return text.splitlines()


@pytest.fixture(scope="module")
def project():
    return serialization.load(JSON)


@pytest.fixture(scope="module")
def route(project):
    return route_project(project)


def neighbours(rows, x, y):
    """The grid characters of the four cells that share an edge with ``(x, y)``, fabric beyond the border."""
    out = []
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        u, v = x + dx, y + dy
        out.append(rows[v][u] if 0 <= v < len(rows) and 0 <= u < len(rows[v]) else ".")
    return out


def regions(rows, char):
    """The 4-connected regions of ``char``, each a set of cells."""
    todo = {(x, y) for y, row in enumerate(rows) for x, c in enumerate(row) if c == char}
    found = []
    while todo:
        stack = [todo.pop()]
        region = set(stack)
        while stack:
            x, y = stack.pop()
            for cell in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if cell in todo:
                    todo.remove(cell)
                    region.add(cell)
                    stack.append(cell)
        found.append(region)
    return found


# -- the text grid and the generated JSON ------------------------------------------


def test_text_file_parses(text, rows):
    assert len(rows) == 38
    assert all(len(row) == 23 for row in rows)
    assert set("".join(rows)) == {".", "R", "L", "D", "B"}
    assert tool.parse_grid(text) == rows


def test_the_generator_refuses_an_unknown_colour(text):
    with pytest.raises(ValueError, match="row 1 has 'G'; only '.', 'B', 'D', 'L' and 'R' are allowed"):
        tool.parse_grid("G" + text[1:])


def test_json_is_generated_from_the_text_by_the_serializer():
    assert JSON.read_text(encoding="utf-8") == tool.generate()


def test_round_trip_reconstructs_the_text_exactly(text, project):
    assert "\n".join(tool.grid_of(project)) + "\n" == text


def test_cell_counts_per_colour(text, project):
    counts = {c.id: sum(cell.colour_id == c.id for cell in project.cells) for c in project.colours}
    assert counts == COUNTS
    assert {colour: text.count(char) for colour, char in CHARACTERS.items()} == COUNTS


def test_palette_settings_and_empty_fields(project):
    """The chart's legend order and thread numbers (in the names: they look like Anchor, not DMC, numbers)."""
    assert [(c.id, c.name, c.rgb, c.symbol, c.dmc_code) for c in project.colours] == [
        ("red", "Bright red (46)", "#d2221f", "circle", None),
        ("light_green", "Light moss green (266)", "#758248", "triangle_up", None),
        ("dark_green", "Dark dull green (878)", "#486b5d", "diamond", None),
        ("brown", "Dark peat brown (381)", "#510c0b", "square", None),
    ]
    assert project.name == "red_currant"
    assert (project.width, project.height, project.fabric_count) == (23, 38, 14)
    assert project.route_settings == RouteSettings()
    assert project.ornaments == ()
    assert json.loads(JSON.read_text(encoding="utf-8"))["symmetry"] is None


def test_each_berry_has_one_brown_spot_inside_it(rows):
    """Ten berries, each with a single brown cell whose four neighbours are red.

    Two berries overlap, so the red forms nine 4-connected regions: the two
    lowest berries are smaller (11 red cells) and the overlapping pair is one
    region of 40.
    """
    spots = [(x, y) for y, row in enumerate(rows) for x, c in enumerate(row) if c == "B"]
    assert len(spots) == 10
    assert all(neighbours(rows, x, y) == ["R"] * 4 for x, y in spots)
    berries = regions(rows, "R")
    assert sorted(len(r) for r in berries) == [11, 11, 20, 20, 20, 20, 20, 20, 40]
    big = max(berries, key=len)
    assert sum(neighbours(rows, x, y).count("B") for x, y in big) == 8  # two spots, each with four red neighbours


def test_the_veins_lie_in_the_leaves_and_the_stems_below_them(rows):
    """Rows 0 to 8 hold only leaves, and every light green cell there (a vein) borders dark green."""
    upper = [(x, y) for y, row in enumerate(rows[:9]) for x, c in enumerate(row) if c == "L"]
    lower = [(x, y) for y, row in enumerate(rows[9:], start=9) for x, c in enumerate(row) if c == "L"]
    assert (len(upper), len(lower)) == (25, 26)
    assert set("".join(rows[:9])) == {".", "D", "L"}
    assert all("D" in neighbours(rows, x, y) for x, y in upper)
    assert max(y for _, y in lower) == 33  # the stem reaches the lowest berries


# -- routing -------------------------------------------------------------------------


def test_route_is_valid_with_threads_in_palette_order(project, route):
    assert validate_route(project, route) == ()
    assert check_compiled(route) == ()
    assert route.present_colours == ("red", "light_green", "dark_green", "brown")
    order = [t.colour_id for t in route.threads]
    assert order == sorted(order, key=route.present_colours.index)
    for thread in route.threads:
        assert {i.colour_id for i in thread.items if isinstance(i, Segment)} == {thread.colour_id}
    # Separate berries, veins and spots are more than the thread-break cost apart, so some threads break.
    breaks = [d for d in route.diagnostics if d.code == "thread_break"]
    assert len(breaks) == len(route.threads) - len(route.present_colours)


def test_every_move_inside_a_block_is_one_orthogonal_step(project, route):
    """Inside each solid block the back is perfect; longer moves only travel between blocks of one colour."""
    inside = [m for moves in moves_inside_regions(project, route).values() for m in moves]
    assert inside and all(m.length == 1 and step_kind(m.p1, m.p2) is StepKind.ORTHOGONAL for m in inside)
    travel = [i for t in route.threads for i in t.items if isinstance(i, BacksideMove)]
    assert len(travel) > len(inside)
    assert max(m.length for m in travel) <= 5


def test_symmetry_detection_reports_nothing(project, route):
    info = detect_symmetry(project)
    assert info == route.symmetry.info
    assert info.global_generators == ()
    (band,) = info.bands
    assert (band.band_id, band.y_range) == ("band_0", (0, 38))
    assert band.primitive_generators == band.route_copy_generators == band.re_solve_generators == ()
    assert band.composite_translation is None
    assert band.self_symmetric_components == ()
    assert route.symmetry.copied_blocks == () and route.symmetry.re_solved_blocks == ()


def test_routing_is_deterministic():
    first = route_project(serialization.load(JSON))
    second = route_project(serialization.load(JSON))
    assert dumps_route(first) == dumps_route(second)
