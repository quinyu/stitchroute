"""Repeats kept with the project and used for routing (SPEC amendment 13).

Every route here is checked against every route invariant and, separately, for doubles: each full cross is
stitched exactly twice (under, then over) and each ornament exactly once, and no front stitch is made twice, so
nothing is doubled on the back by copying a route across a repeat.
"""

from collections import Counter

from hypothesis import given, settings
from hypothesis import strategies as st
from support import BLUE, GOLD, RED, H

from stitchroute.core import serialization
from stitchroute.core.invariants import validate_route
from stitchroute.core.geometry import Diagonal
from stitchroute.core.model import (
    Ornament,
    OrnamentKind,
    Project,
    Repeat,
    RepeatAxis,
    RepeatKind,
    RouteSettings,
)
from stitchroute.core.route import Route, Segment
from stitchroute.editing import EditSession, RepeatSpec, cropped
from stitchroute.routing.compile import check_compiled
from stitchroute.routing.engine import route_project

COLOURS = {"r": "red", "b": "blue", "g": "gold"}


def draw(width: int, height: int, rows: list[str], x0: int = 0, y0: int = 0) -> Project:
    p = Project(width, height, colours=[RED, BLUE, GOLD])
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in COLOURS:
                p.set_cell(x0 + x, y0 + y, COLOURS[ch])
    return p


def repeated(p: Project, *specs: RepeatSpec) -> Project:
    s = EditSession(p)
    for spec in specs:
        s.repeat(spec)
    return s.project


def forgotten(p: Project) -> Project:
    """The same stitches with no kept repeats."""
    q = cropped(p, 0, 0, p.width, p.height)
    q.repeats = ()
    return q


def assert_every_stitch_once(p: Project, route: Route) -> None:
    fronts = [item for t in route.threads for item in t.items if isinstance(item, Segment)]
    places = Counter((min(s.p1, s.p2), max(s.p1, s.p2)) for s in fronts)
    doubled = [k for k, n in places.items() if n > 1]
    assert not doubled, f"front stitches made twice: {doubled[:5]}"
    assert len(fronts) == 2 * len(p.cells) + len(p.ornaments)
    per_cell = Counter(s.cell for s in fronts if s.kind.value != "ornament")
    assert all(per_cell[c.position] == 2 for c in p.cells)
    ornament_places = {(min(o.p1, o.p2), max(o.p1, o.p2)) for o in p.ornaments}
    assert ornament_places <= set(places)


def routed(p: Project) -> Route:
    route = route_project(p)
    assert validate_route(p, route) == ()
    assert check_compiled(route) == ()
    assert_every_stitch_once(p, route)
    return route


def codes(route: Route) -> Counter:
    return Counter(d.code for d in route.diagnostics)


def messages(route: Route, code: str) -> list[str]:
    return [d.message for d in route.diagnostics if d.code == code]


# -- kept repeats copy routes ---------------------------------------------------------


def border_on_a_red_shape() -> Project:
    """A red-and-blue border along rows 1-3, on a red-and-gold shape: no empty row or column between them, and red
    in both, so the pattern, its bands and its colour layers have no repeat to detect."""
    p = draw(36, 9, [".r...", "rbr..", ".r..."])
    for y in range(3, 9):
        for x in range(10, 10 + (y - 2) * 2):
            p.set_cell(x, y, "red" if (x + y) % 3 else "gold")
    return repeated(p, RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 10, band=(0, 2)))


def test_a_kept_repeat_copies_routes_where_detection_finds_none():
    p = border_on_a_red_shape()
    assert p.repeats == (Repeat(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 10, (0, 2), (0, 72)),)
    kept, plain = routed(p), routed(forgotten(p))
    assert len(kept.symmetry.copied_blocks) > len(plain.symmetry.copied_blocks)
    assert any("repeat1_translate_5_0" in m for m in messages(kept, "symmetry_copied"))
    assert not any("repeat1" in m for m in messages(plain, "symmetry_copied"))


def test_flipped_repeats_copy_the_mirrored_pair_never_across_a_mirror():
    for end in (24, 23):  # turning on a grid line, then in the middle of a cell
        p = repeated(draw(32, 3, ["rr..", "r.b.", "..bb"], x0=8), RepeatSpec(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 16, end))
        route = routed(p)
        copied = messages(route, "symmetry_copied")
        assert copied and route.symmetry.copied_blocks
        assert not any("mirror" in m for m in copied)  # a mirror swaps the over-diagonal: never copied across


def test_cells_on_a_turning_line_are_stitched_once():
    # The middle column of each turn is its own mirror image; blocks through it join both sides.
    p = draw(31, 4, ["r..r", "rr.r", "..bb", "g..g"], x0=8)
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "gold", H(11, 3), H(11, 4)))  # a backstitch beside it
    p = repeated(p, RepeatSpec(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 16, 23))
    routed(p)
    q = draw(30, 3, ["rr.", "r.b", "..b"], x0=8)
    q.add_ornament(Ornament("o1", OrnamentKind.DIAGONAL, "gold", H(10, 0), H(11, 1)))  # a half stitch on the turn
    routed(repeated(q, RepeatSpec(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 16, 21)))


def test_a_repeat_down_and_one_across_then_down():
    routed(repeated(draw(3, 24, ["rb", ".b", "r.", "gg"], y0=8), RepeatSpec(RepeatAxis.DOWN, RepeatKind.FLIPPED, 16, 23)))
    p = repeated(
        draw(24, 24, ["rb.", "b.g", ".gg"], x0=6, y0=6),
        RepeatSpec(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 12, 18, band=(6, 8)),
        RepeatSpec(RepeatAxis.DOWN, RepeatKind.FLIPPED, 12, 17),
    )
    assert [r.axis for r in p.repeats] == [RepeatAxis.ACROSS, RepeatAxis.DOWN]
    route = routed(p)
    assert len(route.symmetry.copied_blocks) >= len(routed(forgotten(p)).symmetry.copied_blocks)


# -- kept repeats that the stitches no longer follow ----------------------------------


def test_a_copy_edited_afterwards_is_reported_and_solved_on_its_own():
    s = EditSession(draw(30, 3, [".r...", "rbr.g", ".r..."], x0=10))
    s.repeat(RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 20, 30))
    s.paint([(1, 0)], "gold")
    route = routed(s.project)
    (warning,) = messages(route, "repeat_not_followed")
    assert warning == (
        "repeat 1 (clean, every 5 columns): 1 cell(s) differ from the part repeated (first: column 2, row 1, the part"
        " moved -10 cells); routes are copied only where the stitches follow the repeat"
    )


def test_a_kept_repeat_over_stitches_that_never_followed_it_changes_nothing_wrong():
    p = draw(20, 4, ["rrb.g.r", ".b..gg.", "r..r..b", "ggg.r.."], x0=3)
    p.repeats = [
        Repeat(RepeatAxis.ACROSS, RepeatKind.CLEAN, 6, 10, (0, 3), (0, 40)),
        Repeat(RepeatAxis.DOWN, RepeatKind.FLIPPED, 1, 4, (0, 19), (0, 8)),
    ]
    route = routed(p)
    assert codes(route)["repeat_not_followed"] >= 1


def test_a_partial_copy_at_the_edge_is_not_reported():
    p = repeated(draw(32, 3, ["rr..", "r.b.", "..bb"], x0=8), RepeatSpec(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 16, 23))
    assert codes(routed(p))["repeat_not_followed"] == 0


def test_kept_repeats_survive_saving_and_route_the_same():
    p = border_on_a_red_shape()
    again = serialization.loads(serialization.dumps(p))
    assert again.repeats == p.repeats
    assert serialization.dumps_route(route_project(again)) == serialization.dumps_route(route_project(p))


# -- what the synthetic patterns found --------------------------------------------------


def test_a_two_row_zigzag_routes_whatever_its_length():
    # A detected (1, 1) translation maps one row's crosses onto the other's, but the stitches around them differ,
    # so the copied moves would cost differently: the copy is skipped, not an error (it stopped routing before).
    for n in range(2, 15):
        p = Project(n + 2, 4, colours=[GOLD])
        for x in range(n):
            p.set_cell(x, 1 + x % 2, "gold")
        route = routed(p)
        if n >= 6 and n % 2 == 0:
            (skipped,) = messages(route, "symmetry_copy_skipped")
            assert skipped.startswith("block chain-h-0-1 (gold): not copied to 1 block(s) whose surrounding stitches")
            assert "chain-h-1-2 by translate_1_1" in skipped


def test_a_backstitch_folded_into_a_copied_chain_is_no_entry_of_its_own():
    # Sequenced without symmetry, each backstitch is worked inside the chain of crosses below it; that route's
    # entry is not one of the chain's own, so the representative is not worked from it.
    p = Project(24, 16, colours=[RED, BLUE, GOLD], route_settings=RouteSettings(over_diagonal=Diagonal.SLASH))
    p.set_cell(6, 5, "blue")
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "blue", H(6, 4), H(7, 4)))
    p = repeated(
        p,
        RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 12, 16),
        RepeatSpec(RepeatAxis.DOWN, RepeatKind.CLEAN, 8, 12),
    )
    assert len(p.cells) == 96 and len(p.ornaments) == 12 * 9  # on every line where copies meet
    assert routed(p).symmetry.copied_blocks


def test_an_alternative_plan_that_copies_other_blocks_is_dropped():
    p = Project(24, 16, colours=[RED, BLUE, GOLD], route_settings=RouteSettings(over_diagonal=Diagonal.SLASH))
    for x, y, colour in ((6, 4, "gold"), (6, 5, "blue"), (7, 4, "blue")):
        p.set_cell(x, y, colour)
    for q in (repeated(p, RepeatSpec(RepeatAxis.DOWN, RepeatKind.CLEAN, 8, 12)),):
        routed(q)
        routed(forgotten(q))


# -- random motifs, every kind of repeat ----------------------------------------------

motif_cells = st.lists(
    st.tuples(st.integers(0, 4), st.integers(0, 3), st.sampled_from(sorted(COLOURS.values()))), min_size=1, max_size=12
)
motif_ornaments = st.lists(
    st.tuples(
        st.integers(0, 4), st.integers(0, 3), st.sampled_from(["slash", "backslash", "top", "left"]),
        st.sampled_from(sorted(COLOURS.values())),
    ),
    max_size=3,
)


@settings(max_examples=40)
@given(
    cells=motif_cells,
    ornaments=motif_ornaments,
    axis=st.sampled_from(RepeatAxis),
    kind=st.sampled_from(RepeatKind),
    mid_start=st.booleans(),
    span=st.integers(2, 10),
    whole=st.booleans(),
)
def test_random_motifs_repeated_every_way_stitch_everything_once(cells, ornaments, axis, kind, mid_start, span, whole):
    across = axis is RepeatAxis.ACROSS
    p = Project(18, 10, colours=[RED, BLUE, GOLD]) if across else Project(10, 18, colours=[RED, BLUE, GOLD])

    def at(x: int, y: int) -> tuple[int, int]:
        return (6 + x, 3 + y) if across else (3 + y, 6 + x)

    for x, y, colour in cells:
        p.set_cell(*at(x, y), colour)
    for x, y, shape, colour in ornaments:
        cx, cy = at(x, y)
        a, b = {
            "slash": (H(cx, cy + 1), H(cx + 1, cy)),
            "backslash": (H(cx, cy), H(cx + 1, cy + 1)),
            "top": (H(cx, cy), H(cx + 1, cy)),
            "left": (H(cx, cy), H(cx, cy + 1)),
        }[shape]
        if shape in ("slash", "backslash") and p.cell_at(cx, cy) is not None:
            continue
        try:
            p.add_ornament(Ornament(f"o{len(p.ornaments) + 1}", OrnamentKind.DIAGONAL if "slash" in shape
                                    else OrnamentKind.ORTHOGONAL, colour, a, b))
        except Exception:  # noqa: BLE001 - a clash with an earlier ornament: leave it out
            pass
    start = 12 + (1 if mid_start and kind is RepeatKind.FLIPPED else 0)
    end = start + (span if kind is RepeatKind.FLIPPED else 2 * (span // 2))
    q = repeated(p, RepeatSpec(axis, kind, start, end, whole_copies=whole))
    route = routed(q)
    assert bool(route.threads) == bool(q.cells or q.ornaments)  # copies of an empty part clear everything
    assert codes(route)["repeat_not_followed"] == 0  # the stitches follow a repeat just made
    routed(forgotten(q))
