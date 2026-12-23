"""Stencil chains (SPEC amendment 19): a flipped open repeat worked one stencil at a time, from one mirror line to
the next, each stencil the one before it mirrored and worked backwards, turning on a cross on the mirror line where
that costs least, and no turn on another back step.

The routes are checked against every route invariant and for doubles, as in ``test_open_repeats``.
"""

from __future__ import annotations

from collections import Counter

import pytest
from test_open_repeats import (
    ACROSS,
    CHEVRON,
    CLEAN,
    DOWN,
    FLIPPED,
    STENCIL_BY_STENCIL,
    UNIT_BY_UNIT,
    draw,
    longest_move,
    routed,
    threads_of,
    worked,
)

from stitchroute.core import serialization
from stitchroute.core.geometry import Hole
from stitchroute.core.model import OpenRepeatRouting, Stretch
from stitchroute.routing.chains import chain_options
from stitchroute.routing.perfect import other_corner
from stitchroute.routing.periodic import PeriodicBand
from stitchroute.routing.stencils import StencilChain, solve_stencils
from stitchroute.stretch import stretched

#: The user's diamond band, drawn from the middle of column 0 (between two diamonds) to the middle of column 5 (a
#: diamond's centre): a stencil 5 cells wide, the band repeating every 10.
DIAMOND = ["KKKKKK", "RKKRR.", "KKRR.K", "KRR.KK", "RR.KKR", "KRR.KK", "KKRR.K", "RKKRR.", "KKKKKK"]

#: Flipped bands: rows, and the part's start and end in half cells.
FLIPPED_BANDS = [
    (DIAMOND, 1, 11),
    (CHEVRON, 1, 5),
    (["R...", ".R..", "..R.", "...R"], 0, 8),  # mirror lines on grid lines: no cross on them
    (["..R", ".RR", ".RR", "..R"], 1, 5),  # an even height
    (["KRK", "RKR", "KRK"], 1, 5),  # two colours, each with a cross on a mirror line
    (["RR", "RR"], 1, 3),  # every cross on a mirror line
]


def band_of(rows: list[str], start: int, end: int, copies: int = 6) -> PeriodicBand:
    (band,) = stretched(draw(rows, Stretch(ACROSS, FLIPPED, start, end, copies))).bands
    return band


def colours_of(rows: list[str]) -> list[str]:
    return [name for ch, name in (("R", "red"), ("K", "black")) if any(ch in row for row in rows)]


def period_crosses(band: PeriodicBand, colour: str) -> Counter:
    """The colour's crosses in one period of the band, as (along modulo the period, across)."""
    return Counter(
        (band.along(c.position) % band.period, band.across(c.position))
        for c in band.window.cells
        if c.colour_id == colour
        and band.window_start <= band.along(c.position) < band.window_start + band.period
        and band.in_band(c.position)
    )


def turns_of(chain: StencilChain) -> list[tuple[tuple[int, ...], tuple[int, ...]]]:
    """The crosses and moves of each turn: on the pivot, into it and out of it, or the move across the line."""
    n, m = chain.turned, len(chain.cells)
    ps, pe = chain.pivots
    return [
        ((n - 1,), ((n - 2) % m, n - 1)) if pe is not None else ((), (n - 1,)),
        ((0,), (m - 1, 0)) if ps is not None else ((), (m - 1,)),
    ]


def chain_steps(band: PeriodicBand, chain: StencilChain, periods: range = range(-8, 9)) -> tuple[Counter, list, list]:
    """Every back step of an endless chain, worked out afresh from its crosses, corners and moves; the steps of
    period 0; and each of its turns there, as its steps."""
    steps: Counter = Counter()
    own: list = []
    turns: list = []
    for k in periods:
        dx, dy = band.shifted((0, 0), k)
        inside, travel = [], []
        for t, (x, y) in enumerate(chain.cells):
            entry, exit_ = chain.moves[t - 1].entry, chain.moves[t].exit
            inside.append(frozenset((other_corner(entry).hole(x + dx, y + dy), other_corner(exit_).hole(x + dx, y + dy))))
            path = chain.moves[t].path
            assert path is not None
            moved = [Hole(h.x + dx, h.y + dy) for h in path]
            travel.append([frozenset(pair) for pair in zip(moved, moved[1:])])
        steps.update(inside)
        for path_steps in travel:
            steps.update(path_steps)
        if k == 0:
            own = inside + [s for path_steps in travel for s in path_steps]
            turns = [[inside[c] for c in crosses] + [s for i in moves for s in travel[i]] for crosses, moves in turns_of(chain)]
    return steps, own, turns


@pytest.mark.parametrize("rows, start, end", FLIPPED_BANDS)
def test_a_period_works_every_cross_once_and_the_turned_stencil_is_the_stencil_mirrored_and_reversed(rows, start, end):
    band = band_of(rows, start, end)
    for colour in colours_of(rows):
        solved = solve_stencils(band, colour)
        assert solved is not None
        laid = Counter((band.along(c) % band.period, band.across(c)) for ch in solved.chains for c in ch.cells)
        assert laid == period_crosses(band, colour)
        for chain in solved.chains:
            drawn = list(chain.cells[: chain.turned])
            ps, pe = chain.pivots
            assert (ps is None or drawn[0] == ps) and (pe is None or drawn[-1] == pe)

            def on_line(c, line):
                return 2 * band.along(c) + 1 == line

            kept = [c for c in drawn if not (on_line(c, chain.start_line) or on_line(c, chain.end_line)) or c in (ps, pe)]
            line = chain.end_line
            turned = [(line - x - 1, y) for x, y in reversed(kept)]
            if pe is not None:
                turned = turned[1:]  # the pivot, worked once
            if ps is not None:
                turned = turned[:-1]  # the next period's pivot
            assert list(chain.cells[chain.turned :]) == turned


@pytest.mark.parametrize("rows, start, end", FLIPPED_BANDS)
def test_no_turn_lies_on_another_back_step(rows, start, end):
    band = band_of(rows, start, end)
    for colour in colours_of(rows):
        solved = solve_stencils(band, colour)
        assert solved is not None and not solved.breaks
        for chain in solved.chains:
            steps, own, turns = chain_steps(band, chain)
            assert sum(any(steps[s] > 1 for s in turn) for turn in turns) == chain.turns_doubled == 0, (colour, chain)
            assert sum(steps[s] > 1 for s in own) == chain.doubled


def test_the_diamond_band_turns_red_on_the_centre_of_a_diamond():
    band = band_of(DIAMOND, 1, 11)
    red = solve_stencils(band, "red")
    assert red is not None and red.turns_doubled == 0
    (chain,) = red.chains
    centres = [c for c in chain.pivots if c is not None and band.along(c) % 10 == 5]
    assert [band.across(c) for c in centres] == [4]  # the red cross in the middle of the diamond, row 4 of 9
    assert red.pivot_turns == 2
    # Half a unit at a time costs less here than the cheapest unit chain.
    assert red.period_cost == 80 < min(c.period_cost * band.period // c.period for c in chain_options(band, "red"))
    black = solve_stencils(band, "black")
    assert black is not None and black.turns_doubled == 0


@pytest.mark.parametrize("copies", [2, 3, 6])
def test_the_diamond_band_routes_stencil_by_stencil(copies):
    p = worked(draw(DIAMOND, Stretch(ACROSS, FLIPPED, 1, 11, copies)), STENCIL_BY_STENCIL)
    stitched, route = routed(p)
    assert stitched.width == 6 + 10 * (copies - 1)
    notes = {d.message.split(":")[0]: d.message for d in route.diagnostics if d.code.startswith("open_repeat_")}
    assert set(notes) == {"red", "black"}
    for message in notes.values():
        assert " stencil chain(s) across the open repeat's copies" in message
        assert "2 of 2 on no other back step" in message
    assert threads_of(route) == Counter({"red": 1, "black": 1})
    assert longest_move(route) <= 4


def test_unit_by_unit_takes_stencils_where_they_cost_less():
    stitched, route = routed(draw(DIAMOND, Stretch(ACROSS, FLIPPED, 1, 11, 6)))
    codes = {d.message.split(":")[0]: d.code for d in route.diagnostics if d.code.startswith("open_repeat_")}
    assert codes["red"] == "open_repeat_stencils"
    assert threads_of(route)["red"] == 1


def test_a_clean_repeat_goes_unit_by_unit_even_when_stencils_are_asked_for():
    p = worked(draw(["RRRRR", "R...R"], Stretch(ACROSS, CLEAN, 2, 6, 4)), STENCIL_BY_STENCIL)
    (band,) = stretched(p).bands
    assert band.mirror is None and solve_stencils(band, "red") is None
    _, route = routed(p)
    assert {d.code for d in route.diagnostics if d.code.startswith("open_repeat_")} == {"open_repeat_chains"}


@pytest.mark.parametrize(
    "rows, stretches",
    [
        (["..R"], [Stretch(ACROSS, FLIPPED, 1, 5)]),
        (["R.."], [Stretch(ACROSS, FLIPPED, 1, 5)]),
        (["R"], [Stretch(ACROSS, FLIPPED, 0, 1)]),
        (["R", ".", "."], [Stretch(DOWN, FLIPPED, 1, 5)]),
        (["KRRK", "R..R", "R..R", "KRRK"], [Stretch(ACROSS, FLIPPED, 2, 5, 4), Stretch(DOWN, FLIPPED, 2, 5, 4)]),
    ],
)
@pytest.mark.parametrize("way", list(OpenRepeatRouting))
def test_a_stencil_of_one_cross_on_a_mirror_line_routes(rows, stretches, way):
    # A stencil whose only cross lies on a mirror line starts and ends on that one cross, a pivot at both ends.
    routed(worked(draw(rows, *stretches), way))


def test_a_turn_lies_on_another_back_step_only_if_no_chain_keeps_it_off():
    # The six cheapest chains all turn on another back step; a dearer one does not, and is kept.
    (band,) = stretched(draw(["RKKKK.", "K....K", "KR..KR", "R..RKK"], Stretch(DOWN, FLIPPED, 3, 5, 4))).bands
    found = solve_stencils(band, "black")
    assert found is not None and found.turns_doubled == 0 and found.period_cost == 27


def test_the_setting_is_saved():
    p = worked(draw(CHEVRON, Stretch(ACROSS, FLIPPED, 1, 5, 3)), STENCIL_BY_STENCIL)
    text = serialization.dumps(p)
    assert '"open_repeats": "stencil_by_stencil"' in text
    assert serialization.loads(text).route_settings.open_repeats is STENCIL_BY_STENCIL
    assert UNIT_BY_UNIT is not STENCIL_BY_STENCIL
