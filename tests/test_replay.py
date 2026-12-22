"""The headless replay model (SPEC 7, replay panel; amendment 14)."""

from pathlib import Path

import pytest
from support import BLUE, RED, H

from stitchroute.core import serialization
from stitchroute.core.model import Ornament, OrnamentKind, Project, RouteSettings
from stitchroute.core.route import NeedleStepKind
from stitchroute.replay import BackTurn, Replay, Side, flags_text, hole_text, step_kind_text, travel_class
from stitchroute.routing.engine import route_project

NAMES = {"red": "Red", "blue": "Blue"}


def small() -> Replay:
    """Red: a 2x1 block and a lone cross four steps away (a long jump, not a break); blue: a cross, a backstitch
    and a half stitch."""
    p = Project(8, 3, colours=[RED, BLUE], route_settings=RouteSettings(thread_break_cost=40))
    for x, y, colour in ((0, 0, "red"), (1, 0, "red"), (5, 0, "red"), (2, 2, "blue")):
        p.set_cell(x, y, colour)
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "blue", H(2, 2), H(2, 3)))
    p.add_ornament(Ornament("o2", OrnamentKind.DIAGONAL, "blue", H(4, 2), H(5, 3)))
    return Replay(route_project(p))


def test_positions_count_the_steps_done():
    r = small()
    route = r.route
    travel_units = sum(m.length for t in route.threads for m in t.backside_moves)
    assert len(r) == route.segment_count + travel_units + 2 * len(route.threads) == 25  # acceptance test 10
    assert r.current(0) is None and r.needle(0) is None and r.thread_index(0) is None
    assert r.current(1) is route.steps[0] and r.current(25) is route.steps[24] and r.current(26) is None
    assert (r.clamp(-3), r.clamp(99)) == (0, 25)
    assert [r.stitches_done(p) for p in (0, 1, 2, 3, 25)] == [0, 0, 1, 1, route.segment_count]
    assert r.travel_done(25) == travel_units


def test_the_needle_is_up_at_a_start_and_at_the_back_after_every_other_step():
    r = small()
    sides = {}
    for p in range(1, len(r) + 1):
        step = r.current(p)
        hole, side = r.needle(p)
        sides.setdefault(step.kind, set()).add(side)
        assert hole == (step.p1 if step.kind in (NeedleStepKind.THREAD_START, NeedleStepKind.THREAD_END) else step.p2)
    assert sides == {
        NeedleStepKind.THREAD_START: {Side.FRONT},
        NeedleStepKind.FRONT_STITCH: {Side.BACK},
        NeedleStepKind.TRAVEL: {Side.BACK},
        NeedleStepKind.THREAD_END: {Side.BACK},
    }


def test_jumps_by_colour_and_by_thread():
    r = small()
    assert r.thread_starts == r.colour_starts == (0, 16)
    assert r.next_colour(0) == 1 and r.next_colour(1) == 17 and r.next_colour(17) is None
    assert r.previous_colour(25) == 17 and r.previous_colour(17) == 1 and r.previous_colour(1) == 0
    assert r.next_thread(5) == 17 and r.previous_thread(5) == 1 and r.thread_position(1) == 17
    assert [r.thread_index(p) for p in (1, 16, 17, 25)] == [0, 0, 1, 1]


def test_a_thread_break_is_a_thread_start_but_no_colour_start():
    p = Project(30, 1, colours=[RED])
    p.set_cell(0, 0, "red")
    p.set_cell(29, 0, "red")
    r = Replay(route_project(p))
    assert len(r.thread_starts) == 2 and r.colour_starts == (0,)
    assert r.next_colour(1) is None and r.next_thread(1) == r.thread_starts[1] + 1
    assert "after a thread break" in r.describe(r.thread_starts[1] + 1, NAMES)


def test_the_nearest_step_to_a_point():
    r = small()
    # The cross in column 1, row 1: its centre lies on both diagonals, so the earlier one, the under diagonal.
    assert r.nearest(0.5, 0.5, Side.FRONT) == 2
    assert r.nearest(0.6, 0.4, Side.FRONT) == 2 and r.nearest(0.3, 0.3, Side.FRONT) == 8  # nearer the over one
    assert r.nearest(3.5, 1.0, Side.BACK) == 11  # a unit of the long jump at the back
    assert r.nearest(3.5, 1.0, Side.FRONT) is None and r.nearest(7.5, 2.5, Side.FRONT) is None


def test_lines_by_colour_and_travel_class_for_drawing():
    r = small()
    assert set(r.fronts) == {"red", "blue"}
    assert r.fronts["red"].indices == (1, 3, 5, 7, 12, 14)
    assert [r.fronts["red"].done(p) for p in (0, 2, 8, 25)] == [0, 1, 4, 6]
    assert r.travels["long_jump"].indices == (8, 9, 10, 11) and r.travels["diagonal"].indices == ()
    assert [travel_class(r.steps[i]) for i in (2, 8)] == ["orthogonal", "long_jump"]
    assert r.travel_unit[9] == (2, 4) and r.travel_unit[2] == (1, 1)


def test_each_kind_of_step_in_words():
    r = small()
    assert r.describe(0, NAMES) == "Before the first step: 25 steps in 2 thread(s)."
    assert r.describe(1, NAMES) == "Step 1 of 25, thread 1 of 2 (Red): the thread starts; the needle comes up at (1, 0)."
    assert r.describe(2, NAMES) == (
        "Step 2 of 25, thread 1 of 2 (Red): stitch 1 of 6, the under diagonal of the cross in column 1, row 1, up at"
        " (1, 0) and down at (0, 1); the needle is at the back."
    )
    assert r.describe(3, NAMES).endswith("travel at the back from (0, 1) to (1, 1), an orthogonal step, cost 1.")
    assert r.describe(10, NAMES).endswith("from (2, 1) to (3, 1), step 2 of a long jump of 4, cost 3.")
    assert r.describe(16, NAMES).endswith("the thread ends at (5, 0), fastened at the back.")
    assert r.describe(17, NAMES).endswith("the thread starts in a new colour; the needle comes up at (5, 3).")
    assert "stitch 1 of 4, a half stitch (\\) in column 5, row 3, up at (5, 3)" in r.describe(18, NAMES)
    assert "stitch 4 of 4, a backstitch, up at (2, 3) and down at (2, 2)" in r.describe(24, NAMES)


def test_step_table_texts_match_the_pdf():
    r = small()
    first, stitch, jump, half = r.steps[0], r.steps[1], r.steps[9], r.steps[17]
    assert [step_kind_text(s) for s in (first, stitch, jump, r.steps[23], r.steps[24])] == [
        "thread start", "front stitch (diagonal)", "travel", "front stitch (edge)", "thread end",
    ]
    assert (hole_text(jump.p1), hole_text(jump.p2), hole_text(None)) == ("(2, 1)", "(3, 1)", "")
    assert flags_text(jump) == "long jump" and flags_text(half) == "ornament" and flags_text(first) == ""
    assert flags_text(r.steps[16]) == "colour change"


@pytest.mark.parametrize("name", ["three_cherries", "green_apple"])
def test_a_fixture_replays_every_step(name):
    project = serialization.load(Path(__file__).parent / "fixtures" / f"{name}.json")
    r = Replay(route_project(project))
    assert r.stitches_done(len(r)) == r.route.segment_count
    assert len(r.thread_starts) == len(r.route.threads)
    assert len(r.colour_starts) == len({t.colour_id for t in r.route.threads})
    names = {c.id: c.name for c in project.colours}
    assert all(r.describe(p, names) for p in range(len(r) + 1))


def test_the_back_seen_through_or_turned_over():
    assert [t.mirrors for t in BackTurn] == [(False, False), (True, False), (False, True)]
    assert [t.label for t in BackTurn] == [
        "Seen through from the front", "Turned over left to right", "Turned over top to bottom",
    ]
