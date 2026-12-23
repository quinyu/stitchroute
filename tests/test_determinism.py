"""Deterministic tie-breaking and the absence of hidden nondeterminism."""

import ast
import itertools
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from stitchroute.core.determinism import canonical_sorted, check_cost, hole_key, pick_best, port_key, ranked
from stitchroute.core.errors import AmbiguousTieError
from stitchroute.core.geometry import Corner, Hole
from stitchroute.core.model import Project
from support import BLUE, GOLD, RED

SRC = Path(__file__).resolve().parents[1] / "src"

HOLES = [Hole(2, 1), Hole(0, 1), Hole(1, 0), Hole(3, 0), Hole(0, 2)]


def equal_cost(_item):
    return 5


def test_canonical_order_is_row_major_then_port_then_id():
    ports = [
        ((1, 0), Corner.SE, "b"),
        ((0, 1), Corner.NW, "a"),
        ((1, 0), Corner.NW, "z"),
        ((1, 0), Corner.SE, "a"),
        ((0, 0), Corner.SW, "a"),
        ((0, 0), Corner.NE, "a"),
    ]
    ordered = sorted(ports, key=lambda p: port_key(*p))
    assert ordered == [
        ((0, 0), Corner.NE, "a"),
        ((0, 0), Corner.SW, "a"),
        ((1, 0), Corner.NW, "z"),
        ((1, 0), Corner.SE, "a"),
        ((1, 0), Corner.SE, "b"),
        ((0, 1), Corner.NW, "a"),
    ]
    assert sorted(HOLES, key=hole_key) == [Hole(1, 0), Hole(3, 0), Hole(0, 1), Hole(2, 1), Hole(0, 2)]


def test_tie_is_broken_by_canonical_key_whatever_the_input_order():
    winners = {pick_best(order, cost=equal_cost, key=hole_key) for order in itertools.permutations(HOLES)}
    assert winners == {Hole(1, 0)}  # row-major first among equal costs


def test_port_ties_follow_port_order():
    corners = list(Corner)
    winners = {
        pick_best(order, cost=equal_cost, key=lambda c: port_key((3, 3), c)) for order in itertools.permutations(corners)
    }
    assert winners == {Corner.NW}


def test_cost_wins_over_key():
    assert pick_best(HOLES, cost=lambda h: -h.x, key=hole_key) == Hole(3, 0)


def test_ranking_is_identical_for_every_input_order():
    def cost(h):
        return (h.x + h.y, h.y)

    rankings = {tuple(ranked(order, cost=cost, key=hole_key)) for order in itertools.permutations(HOLES)}
    assert rankings == {(Hole(1, 0), Hole(0, 1), Hole(0, 2), Hole(3, 0), Hole(2, 1))}


def test_shared_key_between_different_candidates_is_refused():
    with pytest.raises(AmbiguousTieError):
        pick_best([Hole(1, 0), Hole(1, 5)], cost=equal_cost, key=lambda h: h.x)


def test_the_same_candidate_twice_is_not_ambiguous():
    assert ranked([Hole(1, 0), Hole(1, 0)], cost=equal_cost, key=hole_key) == [Hole(1, 0)]


@pytest.mark.parametrize("cost", [1.0, float("nan"), True, (1, 2.0), (), "1", None])
def test_non_integer_costs_are_refused(cost):
    with pytest.raises(TypeError):
        check_cost(cost)


def test_mixed_cost_shapes_are_refused():
    costs = {Hole(0, 0): 1, Hole(1, 0): (1, 2)}
    with pytest.raises(TypeError):
        pick_best(costs, cost=costs.__getitem__, key=hole_key)


def test_empty_candidates():
    with pytest.raises(ValueError):
        pick_best([], cost=equal_cost, key=hole_key)
    assert canonical_sorted([], key=hole_key) == []


def test_project_views_do_not_depend_on_edit_order():
    placements = [(0, 0, "red"), (3, 1, "blue"), (1, 2, "gold"), (2, 0, "red"), (0, 3, "blue")]
    views = set()
    for order in itertools.permutations(placements):
        project = Project(4, 4, colours=[RED, BLUE, GOLD])
        for x, y, colour in order:
            project.set_cell(x, y, colour)
        views.add((project.cells, project.segments()))
    assert len(views) == 1


SCRIPT = textwrap.dedent(
    """
    import sys
    from stitchroute.core import *
    from stitchroute.core.samples import demo_project
    from stitchroute.core.serialization import dumps_route
    from stitchroute.routing import compile_route, route_project

    project = demo_project()
    segments = project.segments()
    threads = [Thread(c.id, tuple(s for s in segments if s.colour_id == c.id)[:2]) for c in reversed(project.colours)]
    route = compile_route(threads)
    issues = validate_route(project, route)
    best = pick_best(project.colours, cost=lambda c: 0, key=lambda c: c.id)
    sys.stdout.write(dumps(project))
    sys.stdout.write("\\n".join(f"{i.code.value}|{i.thread_index}|{i.item_index}|{i.message}" for i in issues))
    sys.stdout.write("\\n" + "\\n".join(f"{s.kind.value}|{s.p1}|{s.p2}|{s.flags}" for s in route.steps))
    sys.stdout.write("\\n" + best.id + "\\n")
    one = Project(12, 9, colours=[project.colours[0]])
    for x, y in [(1, 1), (2, 1), (1, 2), (5, 1), (6, 2), (7, 3), (9, 6), (10, 6), (10, 7), (3, 7)]:
        one.set_cell(x, y, project.colours[0].id)
    one.add_ornament(Ornament("b", OrnamentKind.ORTHOGONAL, project.colours[0].id, Hole(4, 5), Hole(5, 5)))
    one.add_ornament(Ornament("a", OrnamentKind.DIAGONAL, project.colours[0].id, Hole(0, 8), Hole(1, 7)))
    sys.stdout.write(dumps_route(route_project(one)))
    sys.stdout.write(dumps_route(route_project(project)))
    frieze = Project(20, 4, colours=list(project.colours))
    for k in range(3):  # an L and its mirror image, repeated by (6, 0): copies and a re-solved pair
        for x, y in [(0, 0), (0, 1), (1, 1), (4, 0), (4, 1), (3, 1)]:
            frieze.set_cell(x + 6 * k, y, project.colours[0].id)
    frieze.add_ornament(Ornament("z", OrnamentKind.ORTHOGONAL, project.colours[2].id, Hole(2, 0), Hole(2, 1)))
    sys.stdout.write(dumps_route(route_project(frieze)))
    near = Project(21, 6, colours=list(project.colours))
    shapes = [(1, 1), (1, 2), (1, 3), (2, 3), (3, 3), (5, 0), (6, 0), (6, 1), (7, 1), (4, 5), (5, 5), (6, 5)]
    for x, y in shapes + [(20 - x, y) for x, y in shapes] + [(10, 1), (10, 2), (10, 3), (16, 4)]:
        near.set_cell(x, y, project.colours[0].id)  # mirrored about column 10 but for (16, 4): mirror copies
    sys.stdout.write(dumps_route(route_project(near)))
    """
)


def test_output_is_identical_across_hash_seeds():
    """String hashing is randomised per process; nothing we output may depend on it."""
    outputs = set()
    for seed in ("0", "1", "2", "3", "12345"):
        env = dict(os.environ, PYTHONHASHSEED=seed, PYTHONPATH=str(SRC))
        result = subprocess.run([sys.executable, "-c", SCRIPT], env=env, capture_output=True, text=True, check=True)
        outputs.add(result.stdout)
    assert len(outputs) == 1
    (output,) = outputs
    assert "missing-segment" in output and "items-not-alternating" in output
    assert output.count("\"format\": \"stitchroute.route\"") == 4  # one colour, the demo, a frieze, a near mirror
    # the frieze is the third route: 4 copied blocks and 1 re-solved, listed by id
    copied = re.findall(r'"copied_blocks": \[([^\]]*)\]', output)[-2].split(", ")
    re_solved = re.findall(r'"re_solved_blocks": \[([^\]]*)\]', output)[-2].split(", ")
    assert (len(copied), len(re_solved)) == (4, 1)
    assert "\"colour_changes\": 2" in output
    assert "symmetry_mirror_copied" in output  # the near mirror's blocks worked as each other's mirror images


FORBIDDEN_MODULES = {"random", "secrets", "uuid"}
FORBIDDEN_CALLS = {"hash", "id"}


def test_source_uses_no_randomness():
    offenders = []
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                names = {(node.module or "").split(".")[0]}
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in FORBIDDEN_CALLS:
                    offenders.append(f"{path.relative_to(SRC)}:{node.lineno}: {node.func.id}()")
                continue
            else:
                continue
            for name in names & FORBIDDEN_MODULES:
                offenders.append(f"{path.relative_to(SRC)}:{node.lineno}: imports {name}")
    assert offenders == []


def test_hypothesis_runs_derandomised():
    from hypothesis import settings

    current = settings()
    assert current.derandomize is True
    assert current.database is None
