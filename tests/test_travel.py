"""Weighted backside travel: integer step costs, the empty-cell rule, long jumps and the search."""

import pytest

from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import Hole
from stitchroute.core.model import Ornament, OrnamentKind, Project, RouteSettings
from stitchroute.core.route import CostBreakdown
from stitchroute.routing.travel import StepCost, TravelGrid, occupied_cells
from support import RED, H

SETTINGS = RouteSettings()  # diagonal_penalty 4, long_jump_penalty 1, empty_cell_penalty 1


def grid(occupied=(), **changes) -> TravelGrid:
    return TravelGrid(6, 6, SETTINGS.replace(**changes), occupied)


def test_orthogonal_and_diagonal_steps():
    g = grid(occupied={(1, 1)})
    assert g.step_cost(H(1, 1), H(2, 1)) == StepCost(1, 0, 0)  # edge above cell (1, 1)
    assert g.step_cost(H(1, 1), H(2, 2)) == StepCost(1, 4, 0)  # crosses cell (1, 1)
    assert g.step_cost(H(1, 1), H(2, 2)).total == 5
    with pytest.raises(ModelError):
        g.step_cost(H(0, 0), H(2, 0))


def test_empty_cell_penalty_for_diagonal_steps():
    """A diagonal step pays the penalty iff the one cell it crosses is blank."""
    g = grid(occupied={(1, 1)})
    assert g.step_cost(H(2, 1), H(1, 2)).empty == 0  # crosses (1, 1)
    assert g.step_cost(H(2, 2), H(3, 3)).empty == 1  # crosses (2, 2), blank


def test_empty_cell_penalty_for_orthogonal_steps():
    """An orthogonal step pays the penalty iff both cells beside its edge are blank."""
    g = grid(occupied={(1, 1)})
    assert g.step_cost(H(1, 2), H(2, 2)).empty == 0  # below (1, 1)
    assert g.step_cost(H(2, 1), H(2, 2)).empty == 0  # right of (1, 1)
    assert g.step_cost(H(1, 1), H(1, 2)).empty == 0  # left of (1, 1)
    assert g.step_cost(H(3, 3), H(4, 3)).empty == 1  # cells (3, 2) and (3, 3), both blank
    assert g.step_cost(H(0, 0), H(1, 0)).empty == 1  # the fabric edge: outside counts as blank


def test_cell_occupancy_rule():
    """Non-blank iff a full cross or a diagonal ornament; an orthogonal ornament occupies no cell."""
    project = Project(4, 4, colours=[RED])
    project.set_cell(0, 0, "red")
    project.add_ornament(Ornament("d", OrnamentKind.DIAGONAL, "red", H(2, 3), H(3, 2)))  # cell (2, 2)
    project.add_ornament(Ornament("h", OrnamentKind.ORTHOGONAL, "red", H(1, 2), H(2, 2)))  # between (1, 1) and (1, 2)
    assert occupied_cells(project) == {(0, 0), (2, 2)}
    assert occupied_cells(project, with_ornaments=False) == {(0, 0)}
    g = TravelGrid.for_project(project)
    assert g.step_cost(H(1, 2), H(2, 2)).empty == 1  # along the orthogonal ornament: still blank fabric


def test_long_jump_penalty_on_every_step_after_the_first():
    g = grid(occupied={(x, y) for x in range(6) for y in range(6)})
    path = (H(0, 0), H(1, 0), H(2, 0), H(3, 0))
    move = g.move(path)
    assert move.step_costs == (1, 2, 2)  # (L - 1) * long_jump_penalty extra
    assert g.breakdown(path) == CostBreakdown(step_cost=3, long_jump_penalty=2)
    assert move.cost == g.breakdown(path).total == 5
    assert g.move((H(0, 0), H(1, 1))).step_costs == (5,)  # one step: no long-jump penalty


def test_search_finds_the_cheapest_path_with_integer_costs():
    g = grid(occupied={(x, y) for x in range(6) for y in range(6)})
    search = g.search((H(0, 0),), None)
    assert search.cost(H(3, 0)) == 3 + 2  # three orthogonal steps, two long-jump penalties
    assert search.path(H(3, 0)) == (H(0, 0), H(1, 0), H(2, 0), H(3, 0))
    assert search.cost(H(1, 1)) == 3  # two orthogonal steps (1 + 1 + 1) beat one diagonal (5)
    assert search.length(H(1, 1)) == 2
    assert search.path(H(1, 1)) == (H(0, 0), H(1, 0), H(1, 1))  # canonical: the (y, x)-first route
    assert isinstance(search.cost(H(5, 5)), int)


def test_zero_length_travel_is_not_a_travel():
    search = grid().search((H(2, 2),), None)
    assert search.cost(H(2, 2)) is None and search.path(H(2, 2)) is None


def test_bounded_search_stops_at_the_limit():
    g = grid(occupied={(x, y) for x in range(6) for y in range(6)})
    search = g.search((H(0, 0),), 5)
    assert search.cost(H(3, 0)) == 5  # exactly at the limit
    assert search.cost(H(4, 0)) is None  # 4 + 3 = 7 > 5
    assert g.best_travel(H(0, 0), H(4, 0), 6) is None
    assert g.best_travel(H(0, 0), H(4, 0), 7) is not None


def test_multi_source_search_reports_the_source():
    g = grid(occupied={(x, y) for x in range(6) for y in range(6)})
    search = g.search((H(0, 0), H(5, 5)), None)
    assert search.source(H(4, 5)) == H(5, 5)
    assert search.source(H(1, 0)) == H(0, 0)
    with pytest.raises(ModelError):
        g.search((Hole(9, 9),), None)
