import itertools

import pytest

from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import (
    Diagonal,
    Point,
    Segment,
    StepKind,
    chebyshev,
    manhattan,
    step_kind,
)


def test_step_kind_classifies_every_offset():
    origin = Point(5, 5)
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


def test_points_sort_row_major():
    points = [Point(2, 0), Point(0, 1), Point(1, 0), Point(0, 0)]
    assert sorted(points) == [Point(0, 0), Point(1, 0), Point(2, 0), Point(0, 1)]


@pytest.mark.parametrize("bad", [1.0, True, "1", None])
def test_point_rejects_non_integers(bad):
    with pytest.raises(ModelError):
        Point(bad, 0)


def test_cell_diagonals():
    assert Diagonal.SLASH.segment(2, 3) == Segment(Point(2, 4), Point(3, 3))
    assert Diagonal.BACKSLASH.segment(2, 3) == Segment(Point(2, 3), Point(3, 4))
    assert Diagonal.SLASH.other is Diagonal.BACKSLASH
    assert Diagonal.BACKSLASH.other is Diagonal.SLASH
    assert (Diagonal.SLASH.glyph, Diagonal.BACKSLASH.glyph) == ("/", "\\")


def test_segment_is_undirected_and_canonical():
    segment = Segment(Point(3, 4), Point(2, 3))
    assert (segment.a, segment.b) == (Point(2, 3), Point(3, 4))
    assert segment == Segment(Point(2, 3), Point(3, 4))
    assert hash(segment) == hash(Segment(Point(2, 3), Point(3, 4)))
    with pytest.raises(ModelError):
        Segment(Point(1, 1), Point(1, 1))


@pytest.mark.parametrize("diagonal", list(Diagonal))
def test_diagonal_cell_round_trip(diagonal):
    assert diagonal.segment(4, 7).diagonal_cell() == ((4, 7), diagonal)


def test_diagonal_cell_rejects_other_segments():
    for segment in (Segment(Point(0, 0), Point(1, 0)), Segment(Point(0, 0), Point(2, 2))):
        with pytest.raises(ModelError):
            segment.diagonal_cell()


def test_distances():
    assert chebyshev(Point(0, 0), Point(3, -1)) == 3
    assert manhattan(Point(0, 0), Point(3, -1)) == 4
