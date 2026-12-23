"""Mirror copies (SPEC amendment 25): blocks worked as the mirror image of another block's route, worked backwards,
about the line most of a colour's crosses are mirrored across."""

from __future__ import annotations

import pytest

from stitchroute.core.invariants import validate_route
from stitchroute.core.model import Project, Segment, SegmentRole
from stitchroute.core.route import BacksideMove
from stitchroute.routing import engine, route_project
from stitchroute.routing.blocks import block_items, block_ports, decompose
from stitchroute.routing.mirror_copies import MirrorAxis, mirror_axes, mirror_plans, mirrored_backwards
from stitchroute.routing.symmetry import analyse_symmetry, plan_colour
from stitchroute.routing.travel import TravelGrid
from support import BLUE, RED

#: Left of column 10, an L, a zigzag and a bar; right of it their mirror images, but the bar's has one cross more
#: (at (16, 4)); on column 10 a bar of its own.
L_SHAPE = [(1, 1), (1, 2), (1, 3), (2, 3), (3, 3)]
ZIGZAG = [(5, 0), (6, 0), (6, 1), (7, 1)]
BAR = [(4, 5), (5, 5), (6, 5)]
MIDDLE = [(10, 1), (10, 2), (10, 3)]
EXTRA = (16, 4)


def mirrored(cells, total=20):
    return [(total - x, y) for x, y in cells]


def near_mirror() -> Project:
    project = Project(21, 6, name="Near mirror", colours=[RED, BLUE])
    for x, y in L_SHAPE + ZIGZAG + BAR + MIDDLE + mirrored(L_SHAPE + ZIGZAG + BAR) + [EXTRA]:
        project.set_cell(x, y, "red")
    return project


def block_id(project: Project, colour_id: str, cells) -> str:
    blocks, _ = decompose(project, colour_id)
    (found,) = [b.id for b in blocks if set(b.cells) == set(cells)]
    return found


def colour_cost(project: Project, route) -> int:
    """The route's moves, and the break cost for each thread."""
    settings = project.route_settings
    return sum(
        settings.thread_break_cost + sum(i.cost for i in t.items if isinstance(i, BacksideMove)) for t in route.threads
    )


def without_mirror_copies(monkeypatch, project: Project):
    with monkeypatch.context() as m:
        m.setattr(engine, "mirror_plans", lambda *args, **kwargs: [])
        return route_project(project)


def segments_in(route, cells) -> list[tuple]:
    """The holes of each segment in ``cells``, in route order."""
    wanted = set(cells)
    return [
        ((s.p1.x, s.p1.y), (s.p2.x, s.p2.y))
        for t in route.threads
        for s in t.items
        if isinstance(s, Segment) and s.cell in wanted
    ]


def mirror_notes(route) -> dict[str, str]:
    """The ``symmetry_mirror_copied`` note of each colour that has one."""
    notes = [d.message for d in route.diagnostics if d.code == "symmetry_mirror_copied"]
    by_colour = {note.split(":", 1)[0]: note for note in notes}
    assert len(by_colour) == len(notes)
    return by_colour


def mirrored_pairs(note: str) -> set[tuple[str, str]]:
    """(worked block, copied block) for each pair the note lists."""
    listed = note.split("worked backwards: ", 1)[1].split("; ", 1)[0]
    return {tuple(reversed(entry.split(" from "))) for entry in listed.split(", ")}


# -- the line ----------------------------------------------------------------------------------------------------


def test_the_line_most_crosses_are_mirrored_across():
    cells = {c.position for c in near_mirror().cells}
    (axis,) = mirror_axes(cells)
    assert axis == MirrorAxis(level=False, total=20, matched=len(cells) - 1, crosses=len(cells))
    assert axis.cell((1, 1)) == (19, 1) and axis.cell((10, 2)) == (10, 2)
    assert axis.first_side((9, 0)) and not axis.first_side((10, 0)) and not axis.first_side((11, 0))
    assert axis.describe() == "mirrored left to right about column x = 10"
    assert axis.isometry.cell((1, 1)) == (19, 1)  # the mirror on holes moves cells as the line does


def test_a_level_line_between_two_rows():
    cells = set(L_SHAPE) | {(x, 7 - y) for x, y in L_SHAPE}
    found = mirror_axes(cells)
    assert [(a.level, a.total, a.matched) for a in found] == [(True, 7, len(cells))]
    assert found[0].describe() == "mirrored top to bottom about the line between rows y = 3 and 4"


@pytest.mark.parametrize("own, found", [(3, True), (4, True), (5, False)])
def test_three_quarters_of_the_crosses_must_be_mirrored(own, found):
    """Twelve crosses mirrored across x = 10 (each of a pair counts) and some of their own: 12 of 15 and 12 of 16
    (exactly 3/4) are enough, 12 of 17 is not."""
    pairs = [(x, y) for x in (2, 4, 6) for y in (0, 3)]
    cells = set(pairs) | {(20 - x, y) for x, y in pairs}
    assert len(cells) == 12
    alone = {(1, 7), (12, 9), (15, 11), (3, 13), (18, 15)}
    extra = set(sorted(alone)[:own])
    lines = [a.total for a in mirror_axes(cells | extra) if not a.level]
    assert (lines == [20]) is found


def test_too_few_crosses_give_no_line():
    assert mirror_axes(set()) == [] and mirror_axes({(3, 3)}) == []


# -- the copy ----------------------------------------------------------------------------------------------------


def test_a_route_mirrored_and_worked_backwards_works_the_image_under_diagonal_first():
    project = near_mirror()
    grid = TravelGrid.for_project(project)
    over = project.route_settings.over_diagonal
    blocks, _ = decompose(project, "red")
    (block,) = [b for b in blocks if set(b.cells) == set(L_SHAPE)]
    ports = block_ports(block, over)
    items, problems = block_items(ports, ports.first_entry, ports.first_entry.default_exit, grid)
    assert not problems
    axis = mirror_axes({c.position for c in project.cells})[0]
    copy = mirrored_backwards(items, axis.isometry, grid)
    originals = [s for s in items if isinstance(s, Segment)]
    copies = [s for s in copy if isinstance(s, Segment)]
    assert {s.cell for s in copies} == set(mirrored(L_SHAPE))
    swapped = {SegmentRole.UNDER: SegmentRole.OVER, SegmentRole.OVER: SegmentRole.UNDER}
    for original, image in zip(reversed(originals), copies):
        assert image.cell == axis.cell(original.cell)
        assert (image.p1, image.p2) == (axis.isometry.hole(original.p2), axis.isometry.hole(original.p1))
        assert image.role is swapped[original.role]
        assert (image.orientation is over) == (image.role is SegmentRole.OVER)  # the project's over diagonal on top
    seen: set[tuple[int, int]] = set()
    for image in copies:  # each cross's under diagonal first
        assert (image.role is SegmentRole.UNDER) == (image.cell not in seen)
        seen.add(image.cell)
    moves = [m.cost for m in items if isinstance(m, BacksideMove)]
    assert [m.cost for m in copy if isinstance(m, BacksideMove)] == moves[::-1]


def test_three_ways_for_each_line_and_the_blocks_each_copies():
    project = near_mirror()
    grid = TravelGrid.for_project(project)
    plan = plan_colour(project, "red", analyse_symmetry(project), grid)
    ways = mirror_plans(project, "red", grid, plan, lambda: engine.free_ports(project, "red", grid))
    assert [(w.first, w.agreeing) for w in ways][:2] == [(True, False), (False, False)]
    assert all(w.agreeing for w in ways[2:]) and len(ways) <= 3
    left, right = ways[0], ways[1]
    shapes = {
        frozenset(block_id(project, "red", cells) for cells in (shape, mirrored(shape))) for shape in (L_SHAPE, ZIGZAG)
    }
    assert {frozenset(pair) for pair in left.pairs} == shapes  # not the bar, whose image differs, nor the middle
    assert {(a, b) for a, b in left.pairs} == {(b, a) for a, b in right.pairs}
    assert left.crosses == right.crosses == len(L_SHAPE) + len(ZIGZAG)
    for way in ways:
        assert set(way.plan.copied) == {b for _, b in way.pairs}
        assert way.plan.ports.keys() >= {b for pair in way.pairs for b in pair}
        if way.agreeing:
            assert set(way.pairs) <= set(left.pairs)


# -- the engine ----------------------------------------------------------------------------------------------------


def test_near_mirrored_blocks_are_worked_as_mirror_images(monkeypatch):
    project = near_mirror()
    route = route_project(project)
    assert not validate_route(project, route)
    note = mirror_notes(route)["red"]
    assert note.startswith("red: mirrored left to right about column x = 10 (27 of 28 crosses): 2 block(s)")
    pairs = mirrored_pairs(note)
    assert set(route.symmetry.copied_blocks) == {copy for _, copy in pairs}
    cells_of = {block_id(project, "red", cells): cells for s in (L_SHAPE, ZIGZAG) for cells in (s, mirrored(s))}
    assert {b for pair in pairs for b in pair} == cells_of.keys()
    flip = lambda h: (21 - h[0], h[1])  # noqa: E731 - holes: x -> 21 - x
    for worked, copy in pairs:
        original = segments_in(route, cells_of[worked])
        assert segments_in(route, cells_of[copy]) == [(flip(b), flip(a)) for a, b in reversed(original)]
    assert colour_cost(project, route) <= colour_cost(project, without_mirror_copies(monkeypatch, project))


def test_every_colour_has_its_own_line():
    project = near_mirror()
    blue = [(0, 4), (0, 5), (1, 5)]
    for x, y in blue + mirrored(blue, 8):  # blue: mirrored about column 4
        project.set_cell(x, y, "blue")
    route = route_project(project)
    assert not validate_route(project, route)
    notes = mirror_notes(route)
    assert notes.keys() == {"red", "blue"}
    assert notes["blue"].startswith("blue: mirrored left to right about column x = 4 (every cross): 1 block(s)")


class _Mirrored(list):
    """Placements sequenced with a mirrored way that copies ``copies`` blocks."""

    copies = 0


def _tag_mirrored(monkeypatch, cost):
    """Route with ``cost(its cost, blocks copied)`` as the cost of each way sequenced (0 copied: no mirrored way)."""
    real = engine._sequence_colour

    def tagged(project, colour_id, grid, plan, lanes=engine.NO_LANES):
        placements, frozen, warnings = real(project, colour_id, grid, plan, lanes)
        if plan is not None and any(d.code == "symmetry_mirror_copied" for d in plan.diagnostics):
            placements = _Mirrored(placements)
            placements.copies = len(plan.copied)
        return placements, frozen, warnings

    real_cost = engine.colour_cost
    monkeypatch.setattr(engine, "_sequence_colour", tagged)
    monkeypatch.setattr(engine, "colour_cost", lambda p, g: cost(real_cost(p, g), getattr(p, "copies", 0)))


def test_a_mirrored_way_that_costs_more_is_not_kept(monkeypatch):
    _tag_mirrored(monkeypatch, lambda cost, copies: cost + 10**6 if copies else cost)
    route = route_project(near_mirror())
    assert mirror_notes(route) == {} and route.symmetry.copied_blocks == ()


def test_a_mirrored_way_that_costs_the_same_is_kept(monkeypatch):
    _tag_mirrored(monkeypatch, lambda cost, copies: 1000)
    route = route_project(near_mirror())
    assert len(mirrored_pairs(mirror_notes(route)["red"])) == 2  # all the pairs, not only those that agree


def test_of_the_ways_that_cost_no_more_the_one_copying_most_is_kept(monkeypatch):
    """The way copying only the pair that agrees (the L) costs least here; both others, copying the zigzag too, are
    still no dearer than without mirror copies, so one of them is kept."""
    _tag_mirrored(monkeypatch, lambda cost, copies: {0: 1000, 1: 990}.get(copies, 1000))
    route = route_project(near_mirror())
    assert len(mirrored_pairs(mirror_notes(route)["red"])) == 2


def test_blocks_symmetry_copies_already_are_not_mirrored():
    """Two T shapes, each its own mirror image, so each the other's mirror image and its translate too: the
    translation copies one, and neither is mirrored."""
    project = Project(21, 4, name="Translated", colours=[RED])
    tee = [(2, 1), (3, 1), (4, 1), (3, 2)]
    for x, y in tee + mirrored(tee):
        project.set_cell(x, y, "red")
    route = route_project(project)
    assert route.symmetry.copied_blocks and mirror_notes(route) == {}
