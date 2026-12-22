"""The ``three_cherries`` fixture: three red cherries on black stems under a black leaf.

``fixtures/three_cherries.txt`` is the source of truth; ``three_cherries.json``
is generated from it by ``tools/make_three_cherries.py`` with the serializer.
"""

import importlib.util
import json
from pathlib import Path

import pytest

from stitchroute.core import serialization
from stitchroute.core.geometry import StepKind, step_kind
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import RouteSettings, Segment
from stitchroute.core.route import BacksideMove
from stitchroute.core.serialization import dumps_route
from stitchroute.routing import detect_symmetry, route_project
from stitchroute.routing.blocks import BlockKind, decompose
from stitchroute.routing.compile import check_compiled

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
TEXT = FIXTURES / "three_cherries.txt"
JSON = FIXTURES / "three_cherries.json"

_spec = importlib.util.spec_from_file_location("make_three_cherries", ROOT / "tools" / "make_three_cherries.py")
assert _spec is not None and _spec.loader is not None
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

#: Golden counts, derived once from the text grid.
RED_CELLS = 100
BLACK_CELLS = 66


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
    assert len(lines) == 23
    assert all(len(line) == 22 for line in lines)
    assert set("".join(lines)) == {".", "B", "R"}
    assert tool.parse_grid(text) == lines


@pytest.mark.parametrize(
    "broken, problem",
    [
        ("\n".join(["." * 22] * 22), "22 rows, expected 23"),
        ("\n".join(["." * 22] * 22 + ["." * 21]), "row 23 has 21 characters"),
        ("\n".join(["." * 22] * 22 + ["." * 21 + "G"]), "row 23 has 'G'"),
    ],
)
def test_the_generator_refuses_a_malformed_grid(broken, problem):
    with pytest.raises(ValueError, match=problem):
        tool.parse_grid(broken)


def test_json_is_generated_from_the_text_by_the_serializer():
    assert JSON.read_text(encoding="utf-8") == tool.generate()


def test_round_trip_reconstructs_the_text_exactly(text, project):
    assert "\n".join(tool.grid_of(project)) + "\n" == text


def test_cell_counts_per_colour(text, project):
    counts = {c.id: sum(cell.colour_id == c.id for cell in project.cells) for c in project.colours}
    assert counts == {"red": RED_CELLS, "black": BLACK_CELLS}
    assert (text.count("R"), text.count("B")) == (RED_CELLS, BLACK_CELLS)


def test_palette_settings_and_empty_fields(project):
    assert [(c.id, c.rgb, c.symbol) for c in project.colours] == [
        ("red", "#d01828", "diamond"),
        ("black", "#202020", "square"),
    ]
    assert project.name == "three_cherries"
    assert (project.width, project.height, project.fabric_count) == (22, 23, 14)
    assert project.route_settings == RouteSettings()
    assert project.ornaments == ()
    document = json.loads(JSON.read_text(encoding="utf-8"))
    assert document["symmetry"] is None
    assert document["route_settings"]["over_diagonal"] == "backslash"
    assert document["route_settings"]["routing_mode"] == "perfect"


# -- routing -------------------------------------------------------------------------


def test_route_is_valid_with_both_colours_and_single_colour_threads(project, route):
    assert validate_route(project, route) == ()
    assert check_compiled(route) == ()
    assert route.present_colours == ("red", "black")
    for thread in route.threads:
        assert {i.colour_id for i in thread.items if isinstance(i, Segment)} == {thread.colour_id}
    assert [t.colour_id for t in route.threads] == ["red", "red", "black", "black", "black"]


def test_no_diagonal_backside_move_inside_any_4_connected_region(project, route):
    """Every move between the first and last stitch of a solid block or single cross is one orthogonal step."""
    regions = [
        b for colour in ("red", "black") for b in decompose(project, colour)[0] if b.kind in (BlockKind.SOLID, BlockKind.SINGLE)
    ]
    assert regions
    for block in regions:
        cells = set(block.cells)
        thread = next(t for t in route.threads if any(isinstance(i, Segment) and i.cell in cells for i in t.items))
        positions = [k for k, i in enumerate(thread.items) if isinstance(i, Segment) and i.cell in cells]
        run = thread.items[positions[0] : positions[-1] + 1]
        assert sum(isinstance(i, Segment) for i in run) == 2 * len(cells)  # the block is stitched in one run
        moves = [i for i in run if isinstance(i, BacksideMove)]
        assert not [m for m in moves if any(step_kind(a, b) is StepKind.DIAGONAL for a, b in zip(m.path, m.path[1:]))]
        assert all(m.length == 1 and step_kind(m.p1, m.p2) is StepKind.ORTHOGONAL for m in moves)


def test_symmetry_detection_reports_nothing(project, route):
    """Two-period rule: the leaf and stems repeat nothing; the leaf leans and has a spur at row 3, column 21."""
    info = detect_symmetry(project)
    assert info == route.symmetry.info
    every = list(info.global_generators)
    for band in info.bands:
        every += [*band.primitive_generators, *band.route_copy_generators, *band.re_solve_generators]
    assert not [g for g in every if g.kind.value == "translate"]  # no +1 translation
    assert not [g for g in every if g.orientation_sign == -1]  # no -1 generator (no vertical mirror)
    # What the detector actually reports on this fixture: one band and no generator at all.
    assert [(b.band_id, b.y_range) for b in info.bands] == [("band_0", (0, 23))]
    assert every == []
    assert route.symmetry.copied_blocks == () and route.symmetry.re_solved_blocks == ()


def test_routing_is_deterministic():
    first = route_project(serialization.load(JSON))
    second = route_project(serialization.load(JSON))
    assert dumps_route(first) == dumps_route(second)
