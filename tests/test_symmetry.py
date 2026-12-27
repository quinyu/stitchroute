"""Milestone 4: symmetry detection on exact token grids, orientation signs and safe route copying."""

import itertools
import json
import random

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from stitchroute import cli
from stitchroute.core import serialization
from stitchroute.core.errors import ModelError, RoutingError
from stitchroute.core.geometry import Diagonal, Hole
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import (
    ORIENTATION_SIGNS,
    BandSymmetry,
    Generator,
    GeneratorKind,
    MotifRepeatType,
    Ornament,
    OrnamentKind,
    Project,
    RouteSettings,
    Segment,
    SegmentRole,
    orientation_sign,
)
from stitchroute.core.route import BacksideMove
from stitchroute.core.serialization import dumps_route, route_to_dict
from stitchroute.routing import perfect, route_project, symmetry
from stitchroute.routing.blocks import BlockKind, assemble, block_ports, decompose, sequence
from stitchroute.routing.compile import check_compiled
from stitchroute.routing.symmetry import (
    IDENTITY,
    TokenSet,
    analyse_symmetry,
    compose,
    detect_symmetry,
    generator_isometry,
    kind_of,
    make_generator,
    minimal_translation,
    minimal_translations,
    mirror_diag_bs,
    mirror_diag_fs,
    mirror_h,
    mirror_v,
    pattern_tokens,
    point_candidates,
    rot90,
    rot180,
    rot270,
    split_into_bands,
    transform_items,
    transform_token,
    translate,
)
from stitchroute.routing.travel import TravelGrid
from support import BLUE, GOLD, RED

DIAG, ORTHO = OrnamentKind.DIAGONAL, OrnamentKind.ORTHOGONAL
K = GeneratorKind

L = [(0, 0), (0, 1), (1, 1)]  # chiral L-tromino
L_MIRRORED = [(4, 0), (4, 1), (3, 1)]  # L mirrored in x = 2.5
GAMMA = [(0, 0), (1, 0), (0, 1)]
GAMMA_ROTATED = [(4, 1), (3, 1), (4, 0)]  # GAMMA turned half about (2.5, 1)
TEE = [(0, 0), (1, 0), (2, 0), (1, 1)]
PLUS = [(1, 0), (0, 1), (1, 1), (2, 1), (1, 2)]
HOOK = [(0, 0), (0, 1), (0, 2), (1, 2)]
HOOK_MIRRORED = [(8, 0), (8, 1), (8, 2), (7, 2)]


def project(cells, ornaments=(), *, width=20, height=8, **settings) -> Project:
    p = Project(width, height, colours=[RED, BLUE, GOLD], route_settings=RouteSettings(**settings))
    for (x, y), colour in cells.items():
        p.set_cell(x, y, colour)
    for o in ornaments:
        p.add_ornament(o)
    return p


def shape(cells, dx, dy, colour="red"):
    return {(x + dx, y + dy): colour for x, y in cells}


def front_front_cells():
    """Four chiral L-trominoes repeated by (3, 0)."""
    cells = {}
    for k in range(4):
        cells |= shape(L, 3 * k, 0)
    return cells


def front_back_cells():
    """Three pairs: an L and its mirror image, the pair repeated by (6, 0)."""
    cells = {}
    for k in range(3):
        cells |= shape(L, 6 * k, 0) | shape(L_MIRRORED, 6 * k, 0)
    return cells


def per_colour_cells():
    """Red: a corner and its half turn; blue: an L. The unit repeats by (9, 0)."""
    cells = {}
    for k in range(2):
        cells |= shape(GAMMA, 9 * k, 0) | shape(GAMMA_ROTATED, 9 * k, 0) | shape(L, 9 * k + 6, 0, "blue")
    return cells


def banded_cells():
    """Band 0: red L-trominoes by (3, 0). Band 1 (rows 4-5): blue tees by (4, 0), each mirror-symmetric."""
    cells = {}
    for k in range(3):
        cells |= shape(L, 3 * k, 0)
    for k in range(2):
        cells |= shape(TEE, 4 * k, 4, "blue")
    return cells


def self_symmetric_cells():
    """A hook, a plus on the mirror axis x = 4.5, and the mirrored hook."""
    return shape(HOOK, 0, 0) | shape(PLUS, 3, 0) | shape(HOOK_MIRRORED, 0, 0)


FIXTURES = {
    "front_front": front_front_cells,
    "front_back": front_back_cells,
    "per_colour": per_colour_cells,
    "banded": banded_cells,
    "self_symmetric": self_symmetric_cells,
}


def band(route_or_info, index=0) -> BandSymmetry:
    info = route_or_info.symmetry.info if hasattr(route_or_info, "symmetry") else route_or_info
    return info.bands[index]


def ids(generators):
    return [g.id for g in generators]


def assert_valid(p, route):
    assert validate_route(p, route) == ()
    assert check_compiled(route) == ()
    assert not [d for d in route.diagnostics if d.code == "symmetry_copy_invalid"]


def block_run(route, block_cells):
    """The items that stitch one block: from its first segment to its last, in one thread."""
    cells = set(block_cells)
    for t in route.threads:
        positions = [i for i, item in enumerate(t.items) if isinstance(item, Segment) and item.cell in cells]
        if positions:
            run = list(t.items[positions[0] : positions[-1] + 1])
            assert sum(isinstance(x, Segment) for x in run) == 2 * len(cells)
            return run
    raise AssertionError(f"block {sorted(cells)} not found")


def shape_of(items):
    return [
        (x.p1, x.p2, x.role, x.orientation) if isinstance(x, Segment) else ("move", x.path, x.step_costs)
        for x in items
    ]


def copy_diagnostics(route):
    return [d.message for d in route.diagnostics if d.code == "symmetry_copied"]


# -- 1. orientation signs ---------------------------------------------------------


ALL_KINDS = {
    K.TRANSLATE: translate(3, 1),
    K.ROT180: rot180(5, 3),
    K.ROT90: rot90(4, 4),
    K.ROT270: rot270(5, 3),
    K.MIRROR_V: mirror_v(7),
    K.MIRROR_H: mirror_h(4),
    K.MIRROR_DIAG_BS: mirror_diag_bs(1),
    K.MIRROR_DIAG_FS: mirror_diag_fs(6),
}


def test_orientation_sign_table():
    assert ORIENTATION_SIGNS == {
        K.TRANSLATE: 1, K.ROT180: 1, K.MIRROR_DIAG_BS: 1, K.MIRROR_DIAG_FS: 1,
        K.MIRROR_V: -1, K.MIRROR_H: -1, K.ROT90: -1, K.ROT270: -1,
    }
    assert set(ORIENTATION_SIGNS) == set(GeneratorKind)


@pytest.mark.parametrize("kind", list(GeneratorKind))
def test_orientation_sign_is_what_the_generator_does_to_a_diagonal(kind):
    iso = ALL_KINDS[kind]
    assert kind_of(iso) is kind
    assert iso.sign == orientation_sign(kind) == make_generator(iso).orientation_sign
    for diagonal in Diagonal:
        image = transform_token(iso, ("diagonal", 2, 2, "red", diagonal.value))
        kept = image[4] == diagonal.value
        assert kept == (orientation_sign(kind) == 1)


# -- generators and isometries ----------------------------------------------------


@pytest.mark.parametrize("kind", list(GeneratorKind))
def test_generators_round_trip_and_compose(kind):
    iso = ALL_KINDS[kind]
    g = make_generator(iso)
    assert generator_isometry(g) == iso
    assert compose(iso, iso.inverse()) == IDENTITY == compose(iso.inverse(), iso)
    assert (g.vector is None) != (g.kind is K.TRANSLATE)
    assert make_generator(iso, "red").id == g.id + "@red"
    assert make_generator(iso, "red").preserves_all_colours is False


@pytest.mark.parametrize(
    "iso, expected",
    [
        (mirror_v(5), ("mirror_v_2_0_5", (2, 0, 5))),  # x = 2.5
        (mirror_v(4), ("mirror_v_1_0_2", (1, 0, 2))),  # x = 2
        (mirror_h(3), ("mirror_h_0_2_3", (0, 2, 3))),
        (mirror_diag_bs(-3), ("mirror_diag_bs_1_-1_-3", (1, -1, -3))),  # x - y = -3
        (mirror_diag_fs(8), ("mirror_diag_fs_1_1_8", (1, 1, 8))),  # x + y = 8
        (rot180(3, 5), ("rot180_3_5_2", (3, 5, 2))),  # centre (1.5, 2.5)
        (rot180(4, 6), ("rot180_2_3_1", (2, 3, 1))),  # centre (2, 3)
        (rot90(4, 6), ("rot90_2_3_1", (2, 3, 1))),
        (rot270(3, 5), ("rot270_3_5_2", (3, 5, 2))),
        (translate(4, 0), ("translate_4_0", None)),
    ],
)
def test_generator_ids_and_axes_are_exact_integers(iso, expected):
    g = make_generator(iso)
    assert (g.id, g.axis) == expected
    if g.axis is None:
        return
    p, q, r = g.axis

    def doubled(x2, y2):  # iso on doubled coordinates, so half-cell points stay integers
        return (iso.a * x2 + iso.b * y2 + 2 * iso.e, iso.c * x2 + iso.d * y2 + 2 * iso.f)

    if g.kind in (K.ROT90, K.ROT180, K.ROT270):  # the centre (p/r, q/r) is fixed
        centre = (2 * p // r, 2 * q // r)
        assert doubled(*centre) == centre
    else:  # every point of the line p*x + q*y = r is fixed, and only those
        for x2, y2 in itertools.product(range(-12, 24), repeat=2):
            assert (doubled(x2, y2) == (x2, y2)) == (p * x2 + q * y2 == 2 * r)


def test_rot90_is_clockwise_on_screen():
    """With y downward, a quarter turn takes "right" to "down"."""
    iso = rot90(0, 0)
    assert iso.point(1, 0) == (0, 1)
    assert rot270(0, 0).point(0, 1) == (1, 0)


def test_glide_reflections_and_the_identity_are_not_generators():
    assert kind_of(IDENTITY) is None
    assert kind_of(compose(translate(0, 1), mirror_v(4))) is None  # a glide along the axis
    assert kind_of(compose(translate(2, 0), mirror_v(4))) is K.MIRROR_V  # perpendicular: another mirror


def test_generator_model_validation():
    with pytest.raises(ModelError):
        Generator("g", K.MIRROR_V, axis=(2, 0, 5), orientation_sign=1)  # wrong sign
    with pytest.raises(ModelError):
        Generator("g", K.TRANSLATE, axis=(1, 0, 0))
    with pytest.raises(ModelError):
        Generator("g", K.ROT180, vector=(1, 0))
    with pytest.raises(ModelError):
        Generator("g", K.TRANSLATE, vector=(1, 0), preserves_all_colours=False)  # names no colour
    with pytest.raises(ModelError):
        BandSymmetry("b", (0, 1), (0, 4), route_copy_generators=(make_generator(mirror_v(3)),))
    with pytest.raises(ModelError):
        BandSymmetry("b", (0, 1), (0, 4), re_solve_generators=(make_generator(translate(1, 0)),))
    with pytest.raises(ModelError):
        BandSymmetry("b", (0, 1), (0,))


# -- tokens and detection primitives ---------------------------------------------


def test_tokens_cover_crosses_and_both_ornament_kinds():
    p = project(
        {(1, 1): "red"},
        [
            Ornament("e", ORTHO, "gold", Hole(3, 2), Hole(3, 1)),
            Ornament("d", DIAG, "blue", Hole(5, 1), Hole(4, 2)),
        ],
    )
    assert pattern_tokens(p) == (
        ("cross", 1, 1, "red"),
        ("diagonal", 4, 1, "blue", "slash"),
        ("orthogonal", 3, 1, 3, 2, "gold"),  # canonical endpoints; the ornament id is not compared
    )


def test_a_generator_maps_both_cell_and_edge_tokens():
    m = mirror_v(10)  # x = 5
    assert transform_token(m, ("cross", 1, 2, "red")) == ("cross", 8, 2, "red")
    assert transform_token(m, ("diagonal", 1, 2, "red", "slash")) == ("diagonal", 8, 2, "red", "backslash")
    assert transform_token(m, ("orthogonal", 1, 2, 2, 2, "red")) == ("orthogonal", 8, 2, 9, 2, "red")
    assert transform_token(m, ("orthogonal", 1, 2, 1, 3, "red")) == ("orthogonal", 9, 2, 9, 3, "red")
    r = rot90(4, 4)
    assert transform_token(r, ("orthogonal", 1, 2, 2, 2, "red"))[0] == "orthogonal"
    assert transform_token(r, ("orthogonal", 1, 2, 2, 2, "red"))[1] == transform_token(r, ("orthogonal", 1, 2, 2, 2, "red"))[3]


token_lists = st.lists(
    st.one_of(
        st.tuples(st.just("cross"), st.integers(0, 6), st.integers(0, 3), st.sampled_from(["r", "b"])),
        st.tuples(st.just("diagonal"), st.integers(0, 6), st.integers(0, 3), st.sampled_from(["r", "b"]),
                  st.sampled_from(["slash", "backslash"])),
        st.builds(lambda x, y, c: ("orthogonal", x, y, x + 1, y, c), st.integers(0, 6), st.integers(0, 4),
                  st.sampled_from(["r", "b"])),
        st.builds(lambda x, y, c: ("orthogonal", x, y, x, y + 1, c), st.integers(0, 7), st.integers(0, 3),
                  st.sampled_from(["r", "b"])),
    ),
    min_size=1,
    max_size=12,
)


def test_a_band_periodic_in_two_directions_reports_both_translations():
    """Amendment 6, ruling 2: every minimal independent translation is reported, in search order."""
    cells = {(3 * i, j): "red" for i in range(3) for j in range(2)}  # vertical dominoes three cells apart
    info = detect_symmetry(project(cells))
    (only,) = info.bands
    assert ids(g for g in only.primitive_generators if g.kind is GeneratorKind.TRANSLATE) == [
        "translate_0_1",
        "translate_3_0",
    ]
    assert {"translate_0_1", "translate_3_0"} <= set(ids(only.route_copy_generators))
    assert {"translate_0_1", "translate_3_0"} <= set(ids(info.global_generators))
    frieze = TokenSet.of(pattern_tokens(project({(3 * i, 0): "red" for i in range(3)})))
    assert minimal_translations(frieze) == ((3, 0),)  # one direction only: one translation


@given(tokens=token_lists)
@example(tokens=[("cross", 0, 0, "r"), ("cross", 3, 0, "r"), ("cross", 6, 0, "r")])
@example(tokens=[("cross", 0, 0, "r"), ("orthogonal", 1, 0, 1, 1, "b")])
def test_translation_check_and_search_match_brute_force(tokens):
    assert_search_matches_brute_force(TokenSet.of(tokens))


def assert_search_matches_brute_force(ts):
    x0, y0, x1, y1 = ts.box
    holding = []
    for tx in range(x1 - x0 + 2):
        for ty in range(y1 - y0 + 2):
            if (tx, ty) != (0, 0):
                t = translate(tx, ty)
                assert ts.translation_holds(tx, ty) == (ts.holds_on_overlap(t) and ts.every_token_repeats(t))
                if ts.translation_holds(tx, ty):
                    holding.append((tx, ty))
    in_order = sorted(holding, key=lambda t: (t[0] + t[1], t[1], t[0]))
    expected = in_order[0] if in_order else None
    assert minimal_translation(ts) == expected
    independent = [t for t in in_order if expected and expected[0] * t[1] - expected[1] * t[0] != 0]
    assert minimal_translations(ts) == tuple(in_order[:1] + independent[:1])


@st.composite
def repeated_tokens(draw):
    """A motif laid on a lattice of two periods, cut to a window, with a few strays: many tokens, translations that
    hold or nearly hold, and the extra anchors and middle tokens of amendment 29 all in play."""
    motif = draw(st.lists(st.tuples(st.integers(0, 3), st.integers(0, 2), st.sampled_from(["r", "b"])),
                          min_size=1, max_size=5))
    u = (draw(st.integers(1, 7)), draw(st.integers(0, 2)))
    v = (draw(st.integers(-3, 3)), draw(st.integers(1, 4)))
    laid = {
        ("cross", x + i * u[0] + j * v[0], y + i * u[1] + j * v[1], c)
        for i in range(-2, 8) for j in range(-2, 6) for x, y, c in motif
    }
    wx, wy = draw(st.integers(0, 6)), draw(st.integers(0, 4))
    width, height = draw(st.integers(4, 24)), draw(st.integers(3, 12))
    kept = [t for t in laid if wx <= t[1] < wx + width and wy <= t[2] < wy + height]
    stray = st.tuples(st.just("cross"), st.integers(0, 30), st.integers(0, 16), st.sampled_from(["r", "b"]))
    return kept + draw(st.lists(stray, max_size=3)) or [("cross", 0, 0, "r")]


@given(tokens=repeated_tokens())
@example(tokens=[("cross", x, y, "r") for x in range(0, 24, 3) for y in range(0, 12, 2)] + [("cross", 1, 1, "b")])
def test_the_search_matches_brute_force_on_repeated_motifs(tokens):
    assert_search_matches_brute_force(TokenSet.of(tokens))


def test_a_field_with_nothing_repeated_leaves_no_translation_to_check():
    """Amendment 29: on a picture, the middle tokens' two-period rule and the anchors rule every translation out."""
    pick = random.Random(29)
    ts = TokenSet.of(("cross", x, y, pick.choice("rbgy")) for x in range(40) for y in range(30))
    assert symmetry._translation_candidates(ts) == []
    assert minimal_translations(ts) == ()


@given(tokens=token_lists)
@example(tokens=[("cross", 0, 0, "r"), ("cross", 4, 0, "r")])
def test_one_candidate_per_kind_is_the_same_as_every_axis(tokens):
    """Set equality forces the bounding box onto itself, so only the centred axis can hold."""
    ts = TokenSet.of(tokens)
    found = {kind_of(g): g for g in point_candidates(ts.box) if ts.holds_exactly(g)}
    every = {}
    for s in range(-2, 20):
        for g in (mirror_v(s), mirror_h(s), mirror_diag_bs(s - 9), mirror_diag_fs(s)):
            if ts.holds_exactly(g):
                every.setdefault(kind_of(g), set()).add(g)
        for t in range(-2, 12):
            for g in [rot180(s, t)] + ([rot90(s, t), rot270(s, t)] if (s - t) % 2 == 0 else []):
                if ts.holds_exactly(g):
                    every.setdefault(kind_of(g), set()).add(g)
    assert {k: {g} for k, g in found.items()} == every


def test_split_into_bands():
    p = project(banded_cells())
    bands = split_into_bands(p)
    assert [(b.band_id, b.y_range, b.x_range) for b in bands] == [("band_0", (0, 2), (0, 8)), ("band_1", (4, 6), (0, 7))]
    assert {t[3] for t in bands[0].tokens} == {"red"} and {t[3] for t in bands[1].tokens} == {"blue"}


def strip_cells(*, mirrored=False):
    """Red strips side by side with no empty row: dominoes repeated by (0, 3) in column 0, triples by (0, 4) in column 4.

    With ``mirrored``, the dominoes' half-turn image stands in column 8 and a blue cross at (2, 0) breaks the half
    turn for all colours together.
    """
    cells = {}
    for y0 in (0, 3, 6, 9):
        cells |= {(0, y0): "red", (0, y0 + 1): "red"}
        if mirrored:
            cells |= {(8, 10 - y0): "red", (8, 9 - y0): "red"}
    for y0 in (0, 4, 8):
        cells |= {(4, y): "red" for y in range(y0, y0 + 3)}
    if mirrored:
        cells[(2, 0)] = "blue"
    return cells


def test_strips_that_repeat_differently_are_split_at_empty_columns():
    """No row is empty and the whole does not repeat, but each strip does: one band per strip (amendment 9)."""
    p = project(strip_cells(), width=6, height=11)
    route = route_project(p)
    assert_valid(p, route)
    info = route.symmetry.info
    assert [(b.band_id, b.y_range, b.x_range) for b in info.bands] == [
        ("band_0", (0, 11), (0, 1)),
        ("band_1", (0, 11), (4, 5)),
    ]
    assert ids(info.bands[0].route_copy_generators) == ["translate_0_3", "rot180_1_11_2"]
    assert ids(info.bands[1].route_copy_generators) == ["translate_0_4", "rot180_9_11_2"]
    assert ids(info.global_generators) == ["mirror_h_0_2_11"]  # the only symmetry the two strips share
    assert route.symmetry.copied_blocks == ("solid-0-3", "solid-0-9", "solid-0-6", "solid-4-4", "solid-4-8")


def test_a_colour_layers_symmetry_across_split_strips_is_kept_for_the_whole_pattern():
    """The band of rows would have had the red layer's half turn: split into strips, the whole pattern keeps it."""
    p = project(strip_cells(mirrored=True), width=9, height=11)
    route = route_project(p)
    assert_valid(p, route)
    info = route.symmetry.info
    assert [b.x_range for b in info.bands] == [(0, 1), (2, 3), (4, 5), (8, 9)]
    assert "rot180_9_11_2" not in ids(info.global_generators)  # the blue cross breaks it for all colours
    assert ids(g for g in info.global_generators if g.colour_id == "red")[0] == "rot180_9_11_2@red"
    (dominoes,) = [m for m in copy_diagnostics(route) if m.startswith("block solid-0-0 ")]
    assert "route copied to 7 block(s)" in dominoes and "solid-8-9 by rot180_9_11_2@red" in dominoes
    assert len(route.symmetry.copied_blocks) == 9


def test_a_band_that_repeats_or_whose_strips_do_not_stays_whole():
    """A frieze of separate motifs is one band, and so is a motif that an empty column cuts but nothing repeats."""
    frieze = split_into_bands(project(front_front_cells()))
    assert [(b.y_range, b.x_range) for b in frieze] == [((0, 2), (0, 11))]
    hooks = split_into_bands(project(self_symmetric_cells()))
    assert [(b.y_range, b.x_range) for b in hooks] == [((0, 3), (0, 9))]  # mirror axis x = 4.5


def test_token_columns():
    assert symmetry.token_columns(("cross", 3, 1, "red"), 8) == (3,)
    assert symmetry.token_columns(("orthogonal", 5, 3, 6, 3, "gold"), 8) == (5,)  # along a hole row
    assert symmetry.token_columns(("orthogonal", 5, 3, 5, 4, "gold"), 8) == (4, 5)  # on hole column 5
    assert symmetry.token_columns(("orthogonal", 0, 3, 0, 4, "gold"), 8) == (0,)  # the grid's left edge


def test_edge_ornaments_mark_the_rows_they_touch():
    cells = shape(L, 0, 0) | shape(L, 0, 4)
    vertical = Ornament("v", ORTHO, "gold", Hole(5, 3), Hole(5, 4))  # along row 3
    horizontal = Ornament("h", ORTHO, "gold", Hole(5, 3), Hole(6, 3))  # between rows 2 and 3
    assert [b.y_range for b in split_into_bands(project(cells))] == [(0, 2), (4, 6)]
    assert [b.y_range for b in split_into_bands(project(cells, [vertical]))] == [(0, 2), (3, 6)]
    assert [b.y_range for b in split_into_bands(project(cells, [horizontal]))] == [(0, 6)]


# -- 2. front-front translation ---------------------------------------------------


@pytest.mark.parametrize("over", list(Diagonal))
def test_front_front_translation_copies_the_representative(over):
    p = project(front_front_cells(), over_diagonal=over)
    route = route_project(p)
    assert_valid(p, route)
    b = band(route)
    assert ids(b.primitive_generators) == ["translate_3_0"]
    assert ids(b.route_copy_generators) == ["translate_3_0"] and b.re_solve_generators == ()
    assert b.composite_translation is None and b.motif_repeat_type is MotifRepeatType.FRONT_FRONT
    assert route.symmetry.copied_blocks == ("solid-3-0", "solid-6-0", "solid-9-0")
    assert route.symmetry.re_solved_blocks == ()

    grid = TravelGrid.for_project(p, with_ornaments=False)
    rep = block_run(route, L)
    for k in (1, 2, 3):
        copy = block_run(route, [(x + 3 * k, y) for x, y in L])
        assert shape_of(copy) == shape_of(transform_items(rep, translate(3 * k, 0), grid))
    for t in route.threads:  # no diagonal backside move anywhere, seams included
        assert not any(m.diagonal for m in t.backside_moves)
    assert len(route.threads) == 1


# -- 3. front-back pairs ----------------------------------------------------------


@pytest.mark.parametrize("over", list(Diagonal))
def test_front_back_pair_is_re_solved_and_copied_across_the_composite_translation(over):
    p = project(front_back_cells(), over_diagonal=over)
    route = route_project(p)
    assert_valid(p, route)
    b = band(route)
    assert ids(b.primitive_generators) == ["translate_6_0", "mirror_v_2_0_17"]
    assert ids(b.re_solve_generators) == ["mirror_v_2_0_17"]
    assert all(g.orientation_sign == -1 for g in b.re_solve_generators)
    assert b.composite_translation is not None and b.composite_translation.id == "translate_6_0"
    assert b.composite_translation.orientation_sign == 1
    assert b.motif_repeat_type is MotifRepeatType.FRONT_BACK

    # Pair members: the L orbit and the mirrored-L orbit are solved separately...
    assert route.symmetry.re_solved_blocks == ("solid-4-0",)
    resolved = [d.message for d in route.diagnostics if d.code == "symmetry_resolved"]
    assert resolved == [
        "block solid-4-0 (red) is related to block solid-0-0 by mirror_v_2_0_17 (orientation sign -1):"
        " solved on its own, not copied"
    ]
    # ...and each is copied across the composite translation, never across the mirror.
    assert sorted(route.symmetry.copied_blocks) == ["solid-10-0", "solid-12-0", "solid-16-0", "solid-6-0"]
    assert all("mirror" not in m for m in copy_diagnostics(route))
    grid = TravelGrid.for_project(p, with_ornaments=False)
    for motif in (L, L_MIRRORED):
        rep = block_run(route, motif)
        for k in (1, 2):
            copy = block_run(route, [(x + 6 * k, y) for x, y in motif])
            assert shape_of(copy) == shape_of(transform_items(rep, translate(6 * k, 0), grid))

    # The global over-diagonal is kept by every segment, copied or not.
    for t in route.threads:
        for s in t.segments:
            assert s.orientation is (over if s.role is SegmentRole.OVER else over.other)


# -- 4. chiral motif ---------------------------------------------------------------


def test_chiral_motif_has_no_mirror_and_copies_only_by_translation():
    cells = {}
    for k in range(3):  # a red L and a blue hook, each chiral in its own layer too
        cells |= shape(L, 5 * k, 0) | shape([(2, 0), (3, 0), (3, 1)], 5 * k, 0, "blue")
    p = project(cells)
    route = route_project(p)
    assert_valid(p, route)
    info = route.symmetry.info
    kinds = {g.kind for g in band(route).route_copy_generators + band(route).re_solve_generators}
    kinds |= {g.kind for g in info.global_generators}
    assert kinds == {K.TRANSLATE}
    assert ids(band(route).primitive_generators) == ["translate_5_0"]
    messages = copy_diagnostics(route)
    assert messages and all(" by translate_" in m and "rot" not in m and "mirror" not in m for m in messages)


# -- 5. bands ------------------------------------------------------------------------


def test_banded_detection_reports_each_band_and_only_shared_global_symmetry():
    p = project(banded_cells())
    route = route_project(p)
    assert_valid(p, route)
    info = route.symmetry.info
    assert [(b.band_id, b.y_range) for b in info.bands] == [("band_0", (0, 2)), ("band_1", (4, 6))]
    assert ids(info.bands[0].primitive_generators) == ["translate_3_0"]
    assert ids(info.bands[1].primitive_generators) == ["translate_4_0", "mirror_v_2_0_7"]
    # Each tee is symmetric about its own axis, a mirror the band's mirror and translation
    # generate but that is not itself detected (only x = 3.5 is): no self-symmetric component.
    assert info.bands[1].self_symmetric_components == ()
    assert not any(g.kind is K.MIRROR_V for g in info.global_generators)  # band 0 is chiral
    assert route.symmetry.copied_blocks == ("solid-3-0", "solid-6-0", "solid-4-4")


def test_a_mirror_shared_by_every_band_is_global():
    cells = shape(TEE, 0, 0) | shape(PLUS, 0, 4, "blue")  # both mirror-symmetric about x = 1.5
    info = detect_symmetry(project(cells))
    assert "mirror_v_2_0_3" in ids(info.global_generators)


# -- 6. per-colour layers ----------------------------------------------------------


def test_per_colour_layer_adds_a_half_turn_for_red_only():
    p = project(per_colour_cells())
    route = route_project(p)
    assert_valid(p, route)
    b = band(route)
    assert ids(b.primitive_generators) == ["translate_9_0"]
    assert ids(route.symmetry.info.global_generators) == ["translate_9_0"]
    layer = [g for g in b.route_copy_generators if g.colour_id is not None]
    assert ids(layer) == ["rot180_7_1_1@red"]
    assert layer[0].orientation_sign == 1 and layer[0].preserves_all_colours is False

    red, blue = [m for m in copy_diagnostics(route) if "(red)" in m], [m for m in copy_diagnostics(route) if "(blue)" in m]
    assert red == [
        "block solid-0-0 (red): route copied to 3 block(s): solid-9-0 by translate_9_0,"
        " solid-13-0 by rot180_7_1_1@red, solid-4-0 by translate_9_0 then rot180_7_1_1@red"
    ]
    assert blue == ["block solid-6-0 (blue): route copied to 1 block(s): solid-15-0 by translate_9_0"]

    grid = TravelGrid.for_project(p, with_ornaments=False)
    rep = block_run(route, GAMMA)
    turned = block_run(route, [(x + 9, y) for x, y in GAMMA_ROTATED])
    half_turn = generator_isometry(layer[0])
    assert shape_of(turned) == shape_of(transform_items(rep, half_turn, grid))


def test_layer_generators_deduplicate_against_the_band():
    analysis = analyse_symmetry(project(per_colour_cells()))
    applicable = analysis.applicable((0, 0), "red")
    assert ids(applicable) == ["translate_9_0", "rot180_7_1_1@red"]
    assert ids(analysis.applicable((0, 0), "blue")) == ["translate_9_0"]


# -- 7. self-symmetric component -----------------------------------------------------


def test_self_symmetric_component_on_the_mirror_axis_is_solved_once():
    p = project(self_symmetric_cells())
    route = route_project(p)
    assert_valid(p, route)
    b = band(route)
    assert ids(b.re_solve_generators) == ["mirror_v_2_0_9"]
    assert b.self_symmetric_components == ("solid-4-0",)
    assert route.symmetry.self_symmetric_components == ("solid-4-0",)
    # The mirrored hook is worked as the hook's mirror image, worked backwards (amendment 25): no longer solved again.
    assert route.symmetry.copied_blocks == ("solid-8-0",)
    assert route.symmetry.re_solved_blocks == ()
    (note,) = [d.message for d in route.diagnostics if d.code == "symmetry_mirror_copied"]
    assert note.endswith("worked backwards: solid-8-0 from solid-0-0")
    assert not any("solid-4-0" in d.message for d in route.diagnostics)
    assert len(block_run(route, [(x + 3, y) for x, y in PLUS])) == 2 * len(PLUS) + 2 * len(PLUS) - 1


# -- 8. ornaments are tokens ------------------------------------------------------


def test_an_ornament_breaking_a_symmetry_prevents_it():
    edge = Ornament("e", ORTHO, "red", Hole(2, 0), Hole(2, 1))  # beside the first L only
    broken = route_project(project(front_front_cells(), [edge]))
    every = ids(band(broken).route_copy_generators) + ids(broken.symmetry.info.global_generators)
    assert "translate_3_0" not in every and broken.symmetry.copied_blocks == ()
    restored = route_project(project(front_front_cells()))
    assert "translate_3_0" in ids(band(restored).route_copy_generators)
    assert len(restored.symmetry.copied_blocks) == 3


def test_a_diagonal_ornament_must_mirror_with_its_orientation():
    def mirror_kinds(ornaments):
        b = band(detect_symmetry(project(self_symmetric_cells(), ornaments)))
        return {g.kind for g in b.re_solve_generators if g.colour_id is None}  # all colours together

    a = Diagonal.BACKSLASH.hole_pair(2, 0)
    mirrored = Diagonal.SLASH.hole_pair(6, 0)  # the mirror image of a, in x = 4.5
    same = Diagonal.BACKSLASH.hole_pair(6, 0)
    assert K.MIRROR_V in mirror_kinds([])
    assert K.MIRROR_V not in mirror_kinds([Ornament("a", DIAG, "gold", a.a, a.b)])
    assert K.MIRROR_V in mirror_kinds(
        [Ornament("a", DIAG, "gold", a.a, a.b), Ornament("b", DIAG, "gold", mirrored.a, mirrored.b)]
    )
    assert K.MIRROR_V not in mirror_kinds(
        [Ornament("a", DIAG, "gold", a.a, a.b), Ornament("b", DIAG, "gold", same.a, same.b)]
    )


def test_ornaments_are_never_copied():
    ornaments = [Ornament(f"o{k}", ORTHO, "gold", Hole(3 * k + 2, 0), Hole(3 * k + 2, 1)) for k in range(4)]
    p = project(front_front_cells(), ornaments)
    route = route_project(p)
    assert_valid(p, route)
    assert len(route.symmetry.copied_blocks) == 3
    assert not any("ornament" in b for b in route.symmetry.copied_blocks)


# -- 9. determinism ------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_detection_and_routes_are_deterministic(name):
    p = project(FIXTURES[name]())
    assert detect_symmetry(p) == detect_symmetry(p)
    first = dumps_route(route_project(p))
    assert dumps_route(route_project(project(FIXTURES[name]()))) == first
    # Generators are sorted and their ids are unique within each list.
    for b in detect_symmetry(p).bands:
        for generators in (b.primitive_generators, b.route_copy_generators, b.re_solve_generators):
            assert len(ids(generators)) == len(set(ids(generators)))


def test_detection_does_not_change_the_project():
    p = project(front_back_cells())
    before = serialization.dumps(p)
    info = detect_symmetry(p)
    route_project(p)
    assert info.bands and p.symmetry is None and serialization.dumps(p) == before


# -- 10. validity after copying ----------------------------------------------------


@pytest.mark.parametrize("over", list(Diagonal))
@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_routes_with_copies_are_valid(name, over):
    p = project(FIXTURES[name](), over_diagonal=over)
    route = route_project(p)
    assert_valid(p, route)
    copied = set(route.symmetry.copied_blocks)
    for colour in ("red", "blue"):
        for b in decompose(p, colour)[0]:
            if b.id in copied:  # a copy keeps the representative's move lengths and kinds: unit orthogonal
                run = block_run(route, b.cells)
                assert all(m.length == 1 and not m.diagonal for m in run if isinstance(m, BacksideMove))


def test_an_invalid_copy_is_an_error_not_a_route(monkeypatch):
    real = symmetry.transform_items

    def broken(items, iso, grid):
        copy = real(items, iso, grid)
        return copy[:1] + copy[3:]  # drop a segment and its move

    monkeypatch.setattr(symmetry, "transform_items", broken)
    with pytest.raises(RoutingError) as error:
        route_project(project(front_front_cells()))
    assert error.value.code == "symmetry_copy_invalid"
    assert "copying block solid-0-0 to block solid-3-0" in str(error.value)


def test_a_copy_breaking_a_route_invariant_is_reported(monkeypatch):
    real = symmetry.transform_items

    def swapped(items, iso, grid):
        copy = real(items, iso, grid)
        segments = [i for i, x in enumerate(copy) if isinstance(x, Segment)]
        a, b = segments[0], segments[1]
        copy[a], copy[b] = copy[b], copy[a]  # over before under, moves no longer joined
        return copy

    monkeypatch.setattr(symmetry, "transform_items", swapped)
    with pytest.raises(RoutingError) as error:
        route_project(project(front_front_cells()))
    assert error.value.code == "symmetry_copy_invalid"


def test_chains_are_copied_and_a_fallback_chain_is_not(monkeypatch):
    """A chain that needs weighted travel has no exact route to copy; it is solved normally."""
    p = project({(0, 0): "red", (1, 1): "red", (2, 2): "red", (6, 0): "red", (7, 1): "red", (8, 2): "red"})
    assert [b.kind for b in decompose(p, "red")[0]] == [BlockKind.CHAIN, BlockKind.CHAIN]
    route = route_project(p)
    assert_valid(p, route)
    assert route.symmetry.copied_blocks == ("chain-dr-6-0",)

    def bad_link(a, b, over):
        return perfect.over_corners(over)[0], perfect.under_corners(over)[0]  # never one step for these cells

    monkeypatch.setattr(perfect, "chain_link", bad_link)
    route = route_project(p)
    assert_valid(p, route)
    assert route.symmetry.copied_blocks == ()
    assert [d.code for d in route.diagnostics].count("perfect_fallback") == 2


# -- seams ---------------------------------------------------------------------------


def test_a_copied_ring_keeps_the_ports_it_gets_without_symmetry():
    """Two diamond rings related only by a half turn (an L-tromino pair rules out a translation).

    Each ring is three diagonal chains of three crosses. Without symmetry the
    chains are worked in alternating directions, one orthogonal step apart. The
    representative keeps those ports and the copy gets their image (amendment
    8), so both rings are worked that way; with the first entry and its default
    exit every chain ran the same way and each seam took five travel steps.
    """
    ring = [(2, 0), (1, 1), (3, 1), (0, 2), (2, 2), (4, 2), (1, 3), (3, 3), (2, 4)]
    ell = [(8, 3), (8, 4), (9, 4)]
    w, h = 20, 10
    cells = set(ring) | set(ell)
    cells |= {(w - 1 - x, h - 1 - y) for x, y in cells}
    p = project({c: "red" for c in cells}, width=w, height=h)
    route = route_project(p)
    assert_valid(p, route)
    assert [g.kind for g in route.symmetry.info.global_generators] == [K.ROT180]
    copied = set(route.symmetry.copied_blocks)
    assert {b for b in copied if b.startswith("chain-")} == {"chain-dr-17-5", "chain-dr-16-6", "chain-dr-15-7"}
    assert not [d for d in route.diagnostics if d.code == "symmetry_seam_nonunit"]
    for ring_cells in (set(ring), {(w - 1 - x, h - 1 - y) for x, y in ring}):
        holes = {(x + dx, y + dy) for x, y in ring_cells for dx in (0, 1) for dy in (0, 1)}
        inside = [
            m
            for t in route.threads
            for m in t.items
            if isinstance(m, BacksideMove) and {(m.p1.x, m.p1.y), (m.p2.x, m.p2.y)} <= holes
        ]
        assert len(inside) == 17  # 9 crosses: 9 moves inside them, 6 along the chains, 2 between the chains
        assert all(m.length == 1 for m in inside)


def test_a_non_unit_seam_that_free_ports_could_avoid_is_a_warning():
    """An L-tromino and its half-turn image (no translation relates them): the copy enters at its far corner.

    Two dominoes did this before every minimal independent translation was
    reported (amendment 6); a domino pair is always related by a translation too.
    Since amendment 8 the representative may keep the ports it gets without
    symmetry: here that shortens the seam from 5 travel steps to 3, but a
    half turn still cannot make it one step.
    """
    p = project({c: "red" for c in [(0, 0), (0, 1), (1, 1), (2, 0), (3, 0), (3, 1)]})
    route = route_project(p)
    assert_valid(p, route)
    assert route.symmetry.copied_blocks == ("solid-2-0",)
    assert "rot180_2_1_1" in copy_diagnostics(route)[0]
    seams = [d for d in route.diagnostics if d.code == "symmetry_seam_nonunit"]
    assert [(d.severity.value, d.message) for d in seams] == [
        (
            "warning",
            "seam from block solid-0-0 to block solid-2-0: symmetry fixed their ports, and (1, 1) to (3, 2)"
            " takes 3 travel step(s) where the free ports allow one orthogonal step",
        )
    ]


def test_no_seam_warning_without_fixed_blocks():
    p = project({(0, 0): "red", (1, 0): "red", (0, 2): "red", (1, 2): "red"})
    grid = TravelGrid.for_project(p, with_ornaments=False)
    over = p.route_settings.over_diagonal
    placements = sequence([block_ports(b, over) for b in decompose(p, "red")[0]], grid)
    _, diagnostics = assemble(placements, grid, "red")
    assert not [d for d in diagnostics if d.code == "symmetry_seam_nonunit"]


# -- 11. route JSON and CLI ------------------------------------------------------------


def test_route_json_carries_the_symmetry_report():
    data = route_to_dict(route_project(project(front_back_cells())))
    assert list(data)[:4] == ["format", "schema_version", "summary", "symmetry"]
    report = data["symmetry"]
    assert list(report) == ["bands", "global_generators", "copied_blocks", "re_solved_blocks", "self_symmetric_components"]
    assert report["copied_blocks"] == ["solid-6-0", "solid-12-0", "solid-10-0", "solid-16-0"]  # ids since schema 2
    assert report["re_solved_blocks"] == ["solid-4-0"]
    (b,) = report["bands"]
    assert b["band_id"] == "band_0" and b["y_range"] == [0, 2] and b["x_range"] == [0, 17]
    assert list(b)[:3] == ["band_id", "y_range", "x_range"]
    assert b["motif_repeat_type"] == "front_back"
    assert b["composite_translation"]["vector"] == [6, 0]
    assert b["re_solve_generators"] == [
        {
            "id": "mirror_v_2_0_17", "kind": "mirror_v", "vector": None, "axis": [2, 0, 17],
            "orientation_sign": -1, "preserves_all_colours": True, "colour_id": None,
        }
    ]
    text = dumps_route(route_project(project(front_back_cells())))
    assert json.loads(text)["symmetry"] == report


def test_cli_route_reports_symmetry_with_unchanged_exit_codes(tmp_path, capsys):
    path = tmp_path / "frieze.json"
    serialization.save(project(front_back_cells()), path)
    out = tmp_path / "route.json"
    assert cli.main(["route", str(path), "-o", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert len(data["symmetry"]["copied_blocks"]) == 4
    assert data["symmetry"]["bands"][0]["motif_repeat_type"] == "front_back"
    assert "1 colour(s)" in capsys.readouterr().out
    assert cli.main(["route", str(tmp_path / "missing.json"), "-o", str(out)]) == 2


# -- properties ------------------------------------------------------------------------


motifs = st.lists(st.tuples(st.integers(0, 2), st.integers(0, 2)), min_size=1, max_size=5, unique=True)


@given(motif=motifs, period=st.integers(4, 6), copies=st.integers(2, 4), over=st.sampled_from(Diagonal))
@example(motif=[(0, 0)], period=4, copies=2, over=Diagonal.BACKSLASH)
@example(motif=[(0, 0), (1, 1)], period=4, copies=3, over=Diagonal.SLASH)
def test_repeated_motifs_route_validly(motif, period, copies, over):
    cells = {}
    for k in range(copies):
        cells |= shape(motif, period * k, 0)
    p = project(cells, width=period * copies + 3, height=4, over_diagonal=over)
    route = route_project(p)
    assert_valid(p, route)
    copied = set(route.symmetry.copied_blocks)
    assert copied.isdisjoint(route.symmetry.re_solved_blocks)
    for a, b in itertools.combinations(route.symmetry.copied_blocks, 2):
        assert a != b
