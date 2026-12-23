"""Mirror lanes (SPEC amendment 21): a band that is the same upside down (mirrored across its middle line, glided
half a period along, or turned half round), worked out along one half and back along the other, the second half's
lanes the image of the first's.

Every route here is checked against every route invariant and for doubles, as in ``test_open_repeats``.
"""

from __future__ import annotations

import dataclasses
import random
from collections import Counter

import pytest
from test_open_repeats import OUT_AND_BACK, UNIT_BY_UNIT, ACROSS, CLEAN, band_of, draw, routed, worked

from stitchroute.core.model import Stretch
from stitchroute.core.route import BacksideMove
from stitchroute.routing import engine
from stitchroute.routing.chains import chain_options
from stitchroute.routing.mirror import find_flip, solve_mirror
from stitchroute.routing.periodic import band_nodes, solve_band

#: Two strands, the lower the upper's mirror image.
MIRRORED = ["RRRRRRRR", "R..RRR..", "........", "........", "R..RRR..", "RRRRRRRR"]
#: Two strands, the lower the upper's mirror image moved half a period along.
GLIDED = ["RRRRRRRR", "..RRR..R", "........", "........", "R..R..RR", "RRRRRRRR"]
#: The same turned half round, and neither mirrored nor glided.
TURNED = ["RRR...", "R.....", ".....R", "...RRR"]


@pytest.mark.parametrize(
    "rows, period, kind, turn, shift, centre",
    [
        (MIRRORED, 8, "mirror", 5, 0, None),
        (GLIDED, 8, "glide", 5, 4, None),
        (TURNED, 6, "half turn", 3, 0, 5),
    ],
)
def test_a_band_finds_how_it_is_the_same_upside_down(rows, period, kind, turn, shift, centre):
    flip = find_flip(band_of(rows, period), "red")
    assert flip is not None and (flip.kind, flip.turn, flip.shift) == (kind, turn, shift)
    if centre is not None:
        assert flip.centre % period == centre


@pytest.mark.parametrize("rows, period", [(["RR..", "R..."], 4), (["RRRR"], 4)])
def test_a_band_that_is_not_the_same_upside_down_has_no_flip(rows, period):
    band = band_of(rows, period)
    assert find_flip(band, "red") is None and solve_mirror(band, "red") is None


def test_a_side_of_a_frame_has_no_mirror_lanes():
    band = dataclasses.replace(band_of(MIRRORED, 8), frame=True)
    assert find_flip(band, "red") is None


def assert_laid_once(band, lanes) -> None:
    """Every cross of the band's period is in exactly one lane, and the cost is the crosses and moves."""
    whole = dataclasses.replace(band, period=lanes.period, multiples=(1,))
    laid = Counter(c for cycle in lanes.cycles for c in cycle.cells)
    assert laid == Counter(band_nodes(whole, lanes.colour_id))
    assert lanes.period_cost == lanes.crosses + sum(e.cost for c in lanes.cycles for e in c.edges)


@pytest.mark.parametrize("rows, kind", [(MIRRORED, "mirror"), (GLIDED, "glide")])
def test_two_strands_are_laid_at_two_a_cross_one_the_image_of_the_other(rows, kind):
    band = band_of(rows, 8, multiples=(1, 2))
    lanes = solve_mirror(band, "red")
    assert lanes is not None and lanes.mirrored == kind
    assert_laid_once(band, lanes)
    assert lanes.period_cost * 8 / lanes.period == 48 == 2 * 24  # every move a single step
    # Lanes worked out for the whole band, or unit by unit, cost more.
    plain = solve_band(band, "red")
    assert plain.period_cost * 8 / plain.period > 48
    assert min(c.period_cost * 8 / c.period for c in chain_options(band, "red")) > 48
    # Each lane out along one strand has its image back along the other.
    rows_of = [{band.across(c) for c in cycle.cells} for cycle in lanes.cycles]
    assert all(r <= {0, 1} or r <= {4, 5} for r in rows_of)
    upper = sorted(c.winding for c, r in zip(lanes.cycles, rows_of) if r <= {0, 1})
    lower = sorted(c.winding for c, r in zip(lanes.cycles, rows_of) if r <= {4, 5})
    assert lower == sorted(-w for w in upper)


def test_a_colour_in_one_piece_that_is_its_own_image_has_no_mirror_lanes():
    diamonds = ["..R.", ".R.R", "R...", ".R.R", "..R."]
    band = band_of(diamonds, 4)
    assert find_flip(band, "red") is not None  # mirrored, but cutting it along the middle only costs
    assert solve_mirror(band, "red") is None


def symmetric_band(seed: int) -> tuple[list[str], int]:
    """A random band the same upside down: rows above a middle row, the middle row, and their image."""
    rng = random.Random(seed)
    period = rng.choice([4, 6, 8])
    kind = rng.choice(["mirror", "glide", "half turn"])
    h = rng.choice([1, 2, 3])
    top = [[rng.random() < 0.45 for _ in range(period)] for _ in range(h)]
    middle = [rng.random() < 0.25 for _ in range(period)]
    s = period // 2
    if kind == "mirror":
        image = lambda y, x: top[y][x]  # noqa: E731
    elif kind == "glide":
        image = lambda y, x: top[y][(x - s) % period]  # noqa: E731
        middle = [middle[x] or middle[(x - s) % period] for x in range(period)]
    else:
        image = lambda y, x: top[y][(period - 1 - x) % period]  # noqa: E731
        middle = [middle[x] or middle[(period - 1 - x) % period] for x in range(period)]
    rows = [r for r in top] + [middle] + [[image(y, x) for x in range(period)] for y in reversed(range(h))]
    return ["".join("R" if c else "." for c in r) for r in rows], period


@pytest.mark.parametrize("seed", range(16))
def test_mirror_lanes_lay_every_cross_once_middle_line_included(seed):
    rows, period = symmetric_band(seed)
    band = band_of(rows, period, multiples=(1, 2))
    if band_nodes(band, "red"):
        assert find_flip(band, "red") is not None
    lanes = solve_mirror(band, "red")
    if lanes is not None:
        assert_laid_once(band, lanes)


def moves_cost(route) -> int:
    return sum(m.cost for t in route.threads for m in t.items if isinstance(m, BacksideMove))


@pytest.mark.parametrize("rows", [MIRRORED, GLIDED])
@pytest.mark.parametrize("way", [UNIT_BY_UNIT, OUT_AND_BACK])
def test_the_route_keeps_mirror_lanes_where_they_cost_less(rows, way, monkeypatch):
    p, route = routed(worked(draw(rows, Stretch(ACROSS, CLEAN, 0, 16, 8)), way))
    assert p.width == 64
    notes = {d.message.split(":")[0]: d.code for d in route.diagnostics if d.code.startswith("open_repeat_")}
    assert notes == {"red": "open_repeat_mirror_lanes"}
    with_mirror = moves_cost(route) + 10 * len(route.threads)
    monkeypatch.setattr(engine, "solve_mirror", lambda band, colour_id: None)
    _, without = routed(worked(draw(rows, Stretch(ACROSS, CLEAN, 0, 16, 8)), way))
    assert with_mirror < moves_cost(without) + 10 * len(without.threads)


def test_a_band_in_one_piece_routes_its_usual_way():
    """Mirrored diamonds, but in one piece: no mirror lanes, so the route keeps its lanes out and back."""
    rows = ["..R.", ".R.R", "R...", ".R.R", "..R."]
    _, route = routed(worked(draw(rows, Stretch(ACROSS, CLEAN, 0, 8, 6)), OUT_AND_BACK))
    assert {d.code for d in route.diagnostics if d.code.startswith("open_repeat_")} == {"open_repeat_lanes"}
