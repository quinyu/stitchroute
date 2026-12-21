import itertools

import pytest

from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import (
    Corner,
    Diagonal,
    Hole,
    HolePair,
    StepKind,
    cells_beside_step,
    chebyshev,
    is_unit_step,
    manhattan,
    step_kind,
)


def test_step_kind_classifies_every_offset():
    origin = Hole(5, 5)
    for dx, dy in itertools.product(range(-2, 3), repeat=2):
        kind = step_kind(origin, origin.offset(dx, dy))
        if dx == dy == 0:
            assert kind is StepKind.SAME
        elif abs(dx) + abs(dy) == 1:
            assert kind is StepKind.ORTHOGONAL
        elif abs(dx) == abs(dy) == 1:
            assert kind is StepKind.DIAGONAL
        else:
            assert kind is StepKind.LONG, (dx, dy)
        assert is_unit_step(origin, origin.offset(dx, dy)) == (kind in (StepKind.ORTHOGONAL, StepKind.DIAGONAL))


def test_holes_sort_row_major():
    holes = [Hole(2, 0), Hole(0, 1), Hole(1, 0), Hole(0, 0)]
    assert sorted(holes) == [Hole(0, 0), Hole(1, 0), Hole(2, 0), Hole(0, 1)]


@pytest.mark.parametrize("bad", [1.0, True, "1", None])
def test_hole_rejects_non_integers(bad):
    with pytest.raises(ModelError):
        Hole(bad, 0)


def test_corners_are_in_port_order_and_row_major():
    assert [c.name for c in Corner] == ["NW", "NE", "SW", "SE"]
    assert [c.value for c in Corner] == [0, 1, 2, 3]
    holes = [c.hole(4, 7) for c in Corner]
    assert holes == [Hole(4, 7), Hole(5, 7), Hole(4, 8), Hole(5, 8)]
    assert holes == sorted(holes)  # port order agrees with row-major order


def test_cell_diagonals():
    assert Diagonal.SLASH.hole_pair(2, 3) == HolePair(Hole(3, 3), Hole(2, 4))  # NE-SW
    assert Diagonal.BACKSLASH.hole_pair(2, 3) == HolePair(Hole(2, 3), Hole(3, 4))  # NW-SE
    assert Diagonal.SLASH.corners == (Corner.NE, Corner.SW)
    assert Diagonal.BACKSLASH.corners == (Corner.NW, Corner.SE)
    assert Diagonal.SLASH.other is Diagonal.BACKSLASH
    assert Diagonal.BACKSLASH.other is Diagonal.SLASH
    assert [(d.value, d.glyph) for d in Diagonal] == [("slash", "/"), ("backslash", "\\")]


def test_hole_pair_is_undirected_and_canonical():
    pair = HolePair(Hole(3, 4), Hole(2, 3))
    assert (pair.a, pair.b) == (Hole(2, 3), Hole(3, 4))
    assert pair == HolePair(Hole(2, 3), Hole(3, 4))
    assert {pair: 1}[HolePair(Hole(2, 3), Hole(3, 4))] == 1
    with pytest.raises(ModelError):
        HolePair(Hole(1, 1), Hole(1, 1))


@pytest.mark.parametrize("diagonal", list(Diagonal))
def test_diagonal_cell_round_trip(diagonal):
    assert diagonal.hole_pair(4, 7).diagonal_cell() == ((4, 7), diagonal)


def test_diagonal_cell_rejects_other_pairs():
    for pair in (HolePair(Hole(0, 0), Hole(1, 0)), HolePair(Hole(0, 0), Hole(2, 2))):
        with pytest.raises(ModelError):
            pair.diagonal_cell()


def test_distances():
    assert chebyshev(Hole(0, 0), Hole(3, -1)) == 3
    assert manhattan(Hole(0, 0), Hole(3, -1)) == 4


def test_cells_beside_a_unit_step():
    # A diagonal step crosses one cell, in either direction.
    assert cells_beside_step(Hole(2, 2), Hole(3, 3)) == ((2, 2),)
    assert cells_beside_step(Hole(3, 2), Hole(2, 3)) == ((2, 2),)
    # A horizontal step lies between the cells above and below it.
    assert cells_beside_step(Hole(3, 2), Hole(2, 2)) == ((2, 1), (2, 2))
    # A vertical step lies between the cells left and right of it.
    assert cells_beside_step(Hole(2, 3), Hole(2, 2)) == ((1, 2), (2, 2))
    for a, b in ((Hole(0, 0), Hole(2, 0)), (Hole(0, 0), Hole(0, 0))):
        with pytest.raises(ModelError):
            cells_beside_step(a, b)
