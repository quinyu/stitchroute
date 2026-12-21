"""Deterministic tie-breaking and the absence of hidden nondeterminism."""

import ast
import itertools
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from stitchroute.core.determinism import canonical_sorted, check_cost, pick_best, ranked
from stitchroute.core.errors import AmbiguousTieError
from stitchroute.core.geometry import Point
from stitchroute.core.model import Project
from support import BLUE, GOLD, RED

SRC = Path(__file__).resolve().parents[1] / "src"

CANDIDATES = [Point(2, 1), Point(0, 1), Point(1, 0), Point(3, 0), Point(0, 2)]


def equal_cost(_point):
    return 5


def test_tie_is_broken_by_canonical_key_whatever_the_input_order():
    winners = {pick_best(order, cost=equal_cost, key=lambda p: p.key) for order in itertools.permutations(CANDIDATES)}
    assert winners == {Point(1, 0)}  # row-major first among equal costs


def test_cost_wins_over_key():
    best = pick_best(CANDIDATES, cost=lambda p: -p.x, key=lambda p: p.key)
    assert best == Point(3, 0)


def test_ranking_is_identical_for_every_input_order():
    def cost(p):
        return (p.x + p.y, p.y)

    rankings = {tuple(ranked(order, cost=cost, key=lambda p: p.key)) for order in itertools.permutations(CANDIDATES)}
    assert rankings == {(Point(1, 0), Point(0, 1), Point(0, 2), Point(3, 0), Point(2, 1))}


def test_shared_key_between_different_candidates_is_refused():
    with pytest.raises(AmbiguousTieError):
        pick_best([Point(1, 0), Point(1, 5)], cost=equal_cost, key=lambda p: p.x)


def test_the_same_candidate_twice_is_not_ambiguous():
    assert ranked([Point(1, 0), Point(1, 0)], cost=equal_cost, key=lambda p: p.key) == [Point(1, 0)]


@pytest.mark.parametrize("cost", [1.0, float("nan"), True, (1, 2.0), (), "1", None])
def test_non_integer_costs_are_refused(cost):
    with pytest.raises(TypeError):
        check_cost(cost)


def test_mixed_cost_shapes_are_refused():
    costs = {Point(0, 0): 1, Point(1, 0): (1, 2)}
    with pytest.raises(TypeError):
        pick_best(costs, cost=costs.__getitem__, key=lambda p: p.key)


def test_empty_candidates():
    with pytest.raises(ValueError):
        pick_best([], cost=equal_cost, key=lambda p: p)
    assert canonical_sorted([], key=lambda p: p) == []


def test_project_views_do_not_depend_on_edit_order():
    placements = [(0, 0, "red"), (3, 1, "blue"), (1, 2, "gold"), (2, 0, "red"), (0, 3, "blue")]
    views = set()
    for order in itertools.permutations(placements):
        project = Project(4, 4, colours=[RED, BLUE, GOLD])
        for x, y, colour in order:
            project.set_cell(x, y, colour)
        views.add((project.cells, project.stitch_elements()))
    assert len(views) == 1


SCRIPT = textwrap.dedent(
    """
    from stitchroute.core import *
    from stitchroute.core.samples import demo_project
    import sys

    project = demo_project()
    route = Route.of([Thread(c.id, (Stitch(Point(0, 0), Point(1, 1)),)) for c in reversed(project.colours)])
    issues = validate_route(project, route)
    best = pick_best(project.colours, cost=lambda c: 0, key=lambda c: c.id)
    sys.stdout.write(dumps(project))
    sys.stdout.write("\\n".join(f"{i.code.value}|{i.stitch_index}|{i.message}" for i in issues))
    sys.stdout.write("\\n" + best.id + "\\n")
    """
)


def test_output_is_identical_across_hash_seeds():
    """String hashing is randomised per process; nothing we output may depend on it."""
    outputs = set()
    for seed in ("0", "1", "2", "3", "12345"):
        env = dict(os.environ, PYTHONHASHSEED=seed, PYTHONPATH=str(SRC))
        result = subprocess.run(
            [sys.executable, "-c", SCRIPT], env=env, capture_output=True, text=True, check=True
        )
        outputs.add(result.stdout)
    assert len(outputs) == 1
    (output,) = outputs
    assert "missing-stitch" in output and "colour-mismatch" in output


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
