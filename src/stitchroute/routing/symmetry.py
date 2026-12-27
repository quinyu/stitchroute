"""Symmetry detection on exact token grids, and safe copying of block routes.

Detection (no floats, no tolerances):

* The pattern is a set of *tokens*: a full cross ``("cross", x, y, colour)``,
  a diagonal ornament ``("diagonal", x, y, colour, orientation)`` (its cell
  and which diagonal it is) and an orthogonal ornament
  ``("orthogonal", ax, ay, bx, by, colour)`` on its canonical edge. Ornament
  ids are not compared. A generator maps tokens to tokens through their holes,
  so kinds are preserved and a diagonal changes orientation exactly when the
  generator's orientation sign is -1.
* :func:`split_into_bands`: a cell row is non-empty if it holds a full cross,
  a diagonal ornament or a vertical edge ornament; a horizontal edge ornament
  on hole row ``k`` marks rows ``k - 1`` and ``k`` (both cells it borders,
  inside the grid). Bands are the maximal runs of non-empty rows, top to
  bottom. If that gives one band, it does not repeat (no translation, for all
  colours or any colour layer) and one of its runs of non-empty columns does,
  it is split at its empty columns instead, left to right: strips side by side
  with different repeats (amendment 9). Bands are named ``band_0``,
  ``band_1``, ... in that order.
* Translations: the minimal ``(tx, ty)`` with ``tx, ty >= 0``, not both 0,
  in the order ``tx + ty``, then ``ty``, then ``tx``, that agrees with the
  pattern wherever the shifted pattern overlaps the token bounding box (in
  both directions) and repeats every token: each token's image or pre-image
  lies in the box (two periods at least). Overlap comparison allows a
  trailing partial period.
* Mirrors and rotations: exact set equality of the transformed tokens with
  the tokens. Set equality forces the token bounding box onto itself, so only
  the axis or centre through the middle of the box can work, and only on a
  square box for the diagonal mirrors and quarter turns: testing that one
  candidate per kind is the same as testing every axis and centre.

Repeats kept with the project (amendment 13) add generators for the blocks
that lie wholly inside them: a clean repeat its translation, a flipped one
the translation by twice its length and a mirror at each turning line. They
are used like detected ones, so a route is copied only to a block the repeat
maps a block onto exactly; a ``repeat_not_followed`` warning names blocks
whose copy is missing or different.

Routing (:func:`plan_colour`): full-cross blocks of one colour that +1
generators map exactly onto each other form *orbits*. The representative is
the orbit's first block in canonical order; it is solved with its canonical
ports and its route is copied, through the isometry, to every other block of
the orbit, whose ports are then fixed to the copied ones. Copies are checked
against every route invariant. Nothing is copied across a -1 generator here, and
ornaments and thread-level connections are never copied; a block may still be
worked as its mirror image's route, worked backwards (:mod:`.mirror_copies`,
amendment 25), and is then no longer re-solved.
"""

from __future__ import annotations

import dataclasses
import heapq
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from math import gcd

from stitchroute.core.errors import RoutingError
from stitchroute.core.geometry import Diagonal, Hole, HolePair, StepKind, step_kind
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import (
    BandSymmetry,
    Generator,
    GeneratorKind,
    MotifRepeatType,
    OrnamentKind,
    Project,
    Repeat,
    RepeatAxis,
    RepeatKind,
    Segment,
    SymmetryInfo,
    orientation_sign,
)
from stitchroute.core.route import BacksideMove, CostBreakdown, Diagnostic, Route, Severity, Thread

from .blocks import Block, BlockPorts, Entry, block_items, block_ports, decompose, fixed_ports
from .segments import colours_in_use
from .travel import TravelGrid

Cell = tuple[int, int]
Token = tuple
Box = tuple[int, int, int, int]  # hole bounding box (x0, y0, x1, y1)

_KIND_INDEX = {kind: i for i, kind in enumerate(GeneratorKind)}


# -- isometries ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Isometry:
    """``(x, y) -> (a*x + b*y + e, c*x + d*y + f)`` on holes; ``(a, b, c, d)`` is a signed permutation."""

    a: int
    b: int
    c: int
    d: int
    e: int
    f: int

    @property
    def linear(self) -> tuple[int, int, int, int]:
        return (self.a, self.b, self.c, self.d)

    @property
    def sign(self) -> int:
        """+1 if ``\\`` stays ``\\`` (the image of direction (1, 1) is diagonal), else -1."""
        return 1 if self.a + self.b == self.c + self.d else -1

    def point(self, x: int, y: int) -> tuple[int, int]:
        return (self.a * x + self.b * y + self.e, self.c * x + self.d * y + self.f)

    def hole(self, hole: Hole) -> Hole:
        return Hole(*self.point(hole.x, hole.y))

    def cell(self, cell: Cell) -> Cell:
        """The image of a cell: the top-left corner of the images of its corners."""
        x0, y0 = self.point(cell[0], cell[1])
        x1, y1 = self.point(cell[0] + 1, cell[1] + 1)
        return (min(x0, x1), min(y0, y1))

    def inverse(self) -> Isometry:
        a, b, c, d = self.a, self.c, self.b, self.d  # a signed permutation's inverse is its transpose
        return Isometry(a, b, c, d, -(a * self.e + b * self.f), -(c * self.e + d * self.f))


def compose(outer: Isometry, inner: Isometry) -> Isometry:
    """``outer`` after ``inner``."""
    a1, b1, c1, d1 = outer.linear
    a2, b2, c2, d2 = inner.linear
    return Isometry(
        a1 * a2 + b1 * c2, a1 * b2 + b1 * d2, c1 * a2 + d1 * c2, c1 * b2 + d1 * d2,
        a1 * inner.e + b1 * inner.f + outer.e, c1 * inner.e + d1 * inner.f + outer.f,
    )


IDENTITY = Isometry(1, 0, 0, 1, 0, 0)


def translate(dx: int, dy: int) -> Isometry:
    return Isometry(1, 0, 0, 1, dx, dy)


def mirror_v(s: int) -> Isometry:
    """``x -> s - x``: the axis ``x = s / 2``."""
    return Isometry(-1, 0, 0, 1, s, 0)


def mirror_h(s: int) -> Isometry:
    """``y -> s - y``: the axis ``y = s / 2``."""
    return Isometry(1, 0, 0, -1, 0, s)


def mirror_diag_bs(c: int) -> Isometry:
    """The axis ``x - y = c`` (along ``\\``)."""
    return Isometry(0, 1, 1, 0, c, -c)


def mirror_diag_fs(c: int) -> Isometry:
    """The axis ``x + y = c`` (along ``/``)."""
    return Isometry(0, -1, -1, 0, c, c)


def rot180(sx: int, sy: int) -> Isometry:
    """A half turn about ``(sx / 2, sy / 2)``."""
    return Isometry(-1, 0, 0, -1, sx, sy)


def rot90(sx: int, sy: int) -> Isometry:
    """A quarter turn clockwise on screen (y downward) about ``(sx / 2, sy / 2)``; ``sx = sy`` mod 2."""
    return Isometry(0, -1, 1, 0, (sx + sy) // 2, (sy - sx) // 2)


def rot270(sx: int, sy: int) -> Isometry:
    """A quarter turn anticlockwise on screen about ``(sx / 2, sy / 2)``; ``sx = sy`` mod 2."""
    return Isometry(0, 1, -1, 0, (sx - sy) // 2, (sx + sy) // 2)


_LINEAR_KIND = {
    (1, 0, 0, 1): GeneratorKind.TRANSLATE,
    (-1, 0, 0, -1): GeneratorKind.ROT180,
    (0, -1, 1, 0): GeneratorKind.ROT90,
    (0, 1, -1, 0): GeneratorKind.ROT270,
    (-1, 0, 0, 1): GeneratorKind.MIRROR_V,
    (1, 0, 0, -1): GeneratorKind.MIRROR_H,
    (0, 1, 1, 0): GeneratorKind.MIRROR_DIAG_BS,
    (0, -1, -1, 0): GeneratorKind.MIRROR_DIAG_FS,
}


def kind_of(iso: Isometry) -> GeneratorKind | None:
    """The generator kind of ``iso``; ``None`` for the identity and for glide reflections."""
    kind = _LINEAR_KIND[iso.linear]
    e, f = iso.e, iso.f
    glide = {
        GeneratorKind.TRANSLATE: e == 0 and f == 0,  # the identity
        GeneratorKind.MIRROR_V: f != 0,
        GeneratorKind.MIRROR_H: e != 0,
        GeneratorKind.MIRROR_DIAG_BS: f != -e,
        GeneratorKind.MIRROR_DIAG_FS: f != e,
    }.get(kind, False)
    return None if glide else kind


def _lowest_terms(values: tuple[int, int, int], *, line: bool) -> tuple[int, int, int]:
    g = gcd(gcd(abs(values[0]), abs(values[1])), abs(values[2])) or 1
    a, b, c = (v // g for v in values)
    if line and (a < 0 or (a == 0 and b < 0)):
        a, b, c = -a, -b, -c
    return (a, b, c)


def _axis(iso: Isometry, kind: GeneratorKind) -> tuple[int, int, int]:
    e, f = iso.e, iso.f
    if kind is GeneratorKind.MIRROR_V:
        return _lowest_terms((2, 0, e), line=True)
    if kind is GeneratorKind.MIRROR_H:
        return _lowest_terms((0, 2, f), line=True)
    if kind is GeneratorKind.MIRROR_DIAG_BS:
        return _lowest_terms((1, -1, e), line=True)
    if kind is GeneratorKind.MIRROR_DIAG_FS:
        return _lowest_terms((1, 1, e), line=True)
    if kind is GeneratorKind.ROT180:
        return _lowest_terms((e, f, 2), line=False)
    if kind is GeneratorKind.ROT90:
        return _lowest_terms((e - f, e + f, 2), line=False)
    return _lowest_terms((e + f, f - e, 2), line=False)  # ROT270


def make_generator(iso: Isometry, colour_id: str | None = None) -> Generator:
    """The :class:`Generator` for ``iso``, with its stable id (``@colour`` for a colour-layer one)."""
    kind = kind_of(iso)
    if kind is None:
        raise ValueError(f"{iso} is not a generator kind")
    vector = (iso.e, iso.f) if kind is GeneratorKind.TRANSLATE else None
    axis = None if vector is not None else _axis(iso, kind)
    name = f"{kind.value}_" + "_".join(str(v) for v in (vector or axis))  # type: ignore[union-attr]
    if colour_id is not None:
        name += f"@{colour_id}"
    return Generator(
        name, kind, vector, axis, orientation_sign(kind),
        preserves_all_colours=colour_id is None, colour_id=colour_id,
    )


def generator_isometry(generator: Generator) -> Isometry:
    """The isometry a :class:`Generator` describes."""
    kind = generator.kind
    if kind is GeneratorKind.TRANSLATE:
        assert generator.vector is not None
        return translate(*generator.vector)
    assert generator.axis is not None
    p, q, r = generator.axis
    if kind is GeneratorKind.MIRROR_V:
        return mirror_v(2 * r // p)
    if kind is GeneratorKind.MIRROR_H:
        return mirror_h(2 * r // q)
    if kind is GeneratorKind.MIRROR_DIAG_BS:
        return mirror_diag_bs(r)
    if kind is GeneratorKind.MIRROR_DIAG_FS:
        return mirror_diag_fs(r)
    sx, sy = 2 * p // r, 2 * q // r  # twice the centre
    if kind is GeneratorKind.ROT180:
        return rot180(sx, sy)
    if kind is GeneratorKind.ROT90:
        return rot90(sx, sy)
    return rot270(sx, sy)


def generator_order(generator: Generator, palette: Sequence[str] = ()) -> tuple:
    """Canonical order: all-colour generators first, then by colour (palette order), kind, vector, axis."""
    colour = generator.colour_id
    colour_rank = (0, 0, "") if colour is None else (1, palette.index(colour) if colour in palette else len(palette), colour)
    return (colour_rank, _KIND_INDEX[generator.kind], generator.vector or (), generator.axis or ())


# -- tokens -------------------------------------------------------------------


def pattern_tokens(project: Project) -> tuple[Token, ...]:
    """Every token of the pattern, sorted."""
    tokens: list[Token] = [("cross", c.x, c.y, c.colour_id) for c in project.cells]
    for o in project.ornaments:
        if o.kind is OrnamentKind.DIAGONAL:
            (x, y), orientation = o.holes.diagonal_cell()
            tokens.append(("diagonal", x, y, o.colour_id, orientation.value))
        else:
            tokens.append(("orthogonal", o.p1.x, o.p1.y, o.p2.x, o.p2.y, o.colour_id))
    return tuple(sorted(tokens))


def token_colour(token: Token) -> str:
    return token[5] if token[0] == "orthogonal" else token[3]


def _token_holes(token: Token) -> tuple[tuple[int, int], tuple[int, int]]:
    if token[0] == "orthogonal":
        return (token[1], token[2]), (token[3], token[4])
    return (token[1], token[2]), (token[1] + 1, token[2] + 1)


def transform_token(iso: Isometry, token: Token) -> Token:
    """The image of a token: same kind and colour, mapped through its holes."""
    if token[0] == "cross":
        x, y = iso.cell((token[1], token[2]))
        return ("cross", x, y, token[3])
    if token[0] == "diagonal":
        pair = Diagonal(token[4]).hole_pair(token[1], token[2])
        (x, y), orientation = HolePair(iso.hole(pair.a), iso.hole(pair.b)).diagonal_cell()
        return ("diagonal", x, y, token[3], orientation.value)
    a = iso.point(token[1], token[2])
    b = iso.point(token[3], token[4])
    if (b[1], b[0]) < (a[1], a[0]):
        a, b = b, a
    return ("orthogonal", a[0], a[1], b[0], b[1], token[5])


def token_rows(token: Token, height: int) -> tuple[int, ...]:
    """The cell rows a token makes non-empty (see :func:`split_into_bands`)."""
    if token[0] != "orthogonal":
        return (token[2],)
    if token[1] == token[3]:  # vertical edge: the row it runs along
        return (min(token[2], token[4]),)
    k = token[2]  # horizontal edge on hole row k: both cells it borders
    return tuple(r for r in (k - 1, k) if 0 <= r < height)


def token_columns(token: Token, width: int) -> tuple[int, ...]:
    """The cell columns a token makes non-empty (see :func:`split_into_bands`)."""
    if token[0] != "orthogonal":
        return (token[1],)
    if token[2] == token[4]:  # horizontal edge: the column it runs along
        return (min(token[1], token[3]),)
    k = token[1]  # vertical edge on hole column k: both cells it borders
    return tuple(c for c in (k - 1, k) if 0 <= c < width)


def _box(tokens: Iterable[Token]) -> Box:
    xs: list[int] = []
    ys: list[int] = []
    for token in tokens:
        for x, y in _token_holes(token):
            xs.append(x)
            ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys))


def _inside(token: Token, box: Box) -> bool:
    x0, y0, x1, y1 = box
    return all(x0 <= x <= x1 and y0 <= y <= y1 for x, y in _token_holes(token))


def _probe_order(n: int) -> list[int]:
    """Indices ``0..n-1`` in bit-reversed order: spread out, so a mismatch is usually found early."""
    bits = max(n - 1, 1).bit_length()
    return sorted(range(n), key=lambda i: int(format(i, f"0{bits}b")[::-1], 2))


def _extent(token: Token) -> Box:
    """The token's hole box (canonical orthogonal endpoints are already in order)."""
    if token[0] == "orthogonal":
        return (token[1], token[2], token[3], token[4])
    return (token[1], token[2], token[1] + 1, token[2] + 1)


def _token_class(token: Token) -> tuple:
    """Tokens a translation can map onto each other: same kind, colour and direction."""
    if token[0] == "orthogonal":
        return ("orthogonal", token[5], token[2] == token[4])
    return token[:1] + token[3:]


@dataclass(frozen=True, slots=True)
class _Bitmap:
    """The tokens of one class as an integer: bit ``py * stride + px`` for position ``(px, py)`` in the box."""

    bits: int
    max_x: int  # positions 0 <= px <= max_x, 0 <= py <= max_y
    max_y: int


@dataclass(frozen=True, slots=True)
class TokenSet:
    """A finite set of tokens with its hole bounding box."""

    tokens: tuple[Token, ...]
    members: frozenset[Token]
    box: Box
    probes: tuple[Token, ...]
    #: One bitmap per token class (see :meth:`translation_holds`), in class order.
    bitmaps: tuple[_Bitmap, ...]
    stride: int
    comb: int  # bit 0 of every row: sum of 1 << (row * stride)

    @classmethod
    def of(cls, tokens: Iterable[Token]) -> TokenSet | None:
        ordered = tuple(sorted(set(tokens)))
        if not ordered:
            return None
        probes = tuple(ordered[i] for i in _probe_order(len(ordered)))
        box = _box(ordered)
        x0, y0, x1, y1 = box
        width, height = x1 - x0, y1 - y0
        stride = width + 2  # a spare column: a shifted row never reaches into the next row's window
        classes: dict[tuple, int] = {}
        for token in ordered:
            ex0, ey0, _, _ = _extent(token)
            classes[_token_class(token)] = classes.get(_token_class(token), 0) | 1 << ((ey0 - y0) * stride + ex0 - x0)
        bitmaps = []
        for key in sorted(classes):
            if key[0] == "orthogonal":
                max_x, max_y = (width - 1, height) if key[2] else (width, height - 1)
            else:
                max_x, max_y = width - 1, height - 1
            bitmaps.append(_Bitmap(classes[key], max_x, max_y))
        comb = 0
        for row in range(height + 1):
            comb |= 1 << (row * stride)
        return cls(ordered, frozenset(ordered), box, probes, tuple(bitmaps), stride, comb)

    def holds_exactly(self, iso: Isometry) -> bool:
        """Exact set equality: ``iso`` maps the tokens onto themselves."""
        return all(transform_token(iso, t) in self.members for t in self.probes)

    def holds_on_overlap(self, iso: Isometry) -> bool:
        """``iso`` and its inverse agree with the tokens wherever their images stay in the box; one pair at least."""
        inverse = iso.inverse()
        pairs = 0
        for token in self.probes:
            image = transform_token(iso, token)
            if _inside(image, self.box):
                if image not in self.members:
                    return False
                pairs += 1
            before = transform_token(inverse, token)
            if _inside(before, self.box) and before not in self.members:
                return False
        return pairs > 0

    def every_token_repeats(self, iso: Isometry) -> bool:
        """Every token's image or pre-image under ``iso`` lies in the box: nothing appears only once.

        With :meth:`holds_on_overlap` this is the two-period rule for
        translations: the pattern is made only of repeated material, so it
        holds at least two copies of every part (trailing partial periods and
        gaps between copies allowed). A single motif whose border happens to
        line up after a large shift is not a repeat.
        """
        inverse = iso.inverse()
        return all(
            _inside(transform_token(iso, t), self.box) or _inside(transform_token(inverse, t), self.box)
            for t in self.probes
        )

    def translation_holds(self, tx: int, ty: int) -> bool:
        """:meth:`holds_on_overlap` and :meth:`every_token_repeats` for ``translate(tx, ty)``, ``tx, ty >= 0``.

        Worked on the bitmaps. A token at position ``p`` stays in the box when
        shifted iff ``p + T`` is a valid position of its class, so both
        directions of the overlap comparison say: the bitmap shifted by ``T``
        equals the bitmap on the window ``T <= q <= (max_x, max_y)``. The
        window is also where a shift by ``-T`` stays in the box; a token
        outside both the window and the positions that stay in the box shifted
        by ``+T`` appears only once.
        """
        stride = self.stride
        shift = ty * stride + tx
        pairs = False
        for bitmap in self.bitmaps:
            if tx > bitmap.max_x or ty > bitmap.max_y:
                return False  # no token of this class stays in the box either way
            low_rows = (1 << ((bitmap.max_y + 1) * stride)) - 1
            rows = ((self.comb >> (ty * stride)) << (ty * stride)) & low_rows
            window = rows * ((1 << (bitmap.max_x + 1)) - (1 << tx))
            forward = (self.comb & ((1 << ((bitmap.max_y - ty + 1) * stride)) - 1)) * ((1 << (bitmap.max_x - tx + 1)) - 1)
            if bitmap.bits & ~(window | forward):
                return False
            shifted = bitmap.bits << shift
            if (shifted ^ bitmap.bits) & window:
                return False
            if not pairs and shifted & bitmap.bits & window:
                pairs = True
        return pairs


#: Anchors, each way, besides the first two (see :func:`_translation_candidates`).
EXTRA_ANCHORS = 8
#: Tokens nearest the middle of the box whose two-period rule bounds the translations.
CENTRAL_TOKENS = 8


def _translation_candidates(tokens: TokenSet) -> list[tuple[int, int]]:
    """Every translation that can hold, by ``tx + ty``, then ``ty``, then ``tx``.

    Candidates are pruned with two anchor tokens: if anchor ``a`` shifted by
    ``T`` lies in the box, it must land on a token of its class, so ``T`` is
    one of the offsets from ``a`` to those tokens; likewise backwards for
    anchor ``b``. :data:`EXTRA_ANCHORS` more each way, the next in the same
    order, prune the same way. The two-period rule prunes too: each of the
    :data:`CENTRAL_TOKENS` tokens nearest the middle must stay in the box
    shifted one way or the other, so no translation reaches much past half
    the box. Only translations none of them rules out are left; each rule is
    one :meth:`TokenSet.translation_holds` checks, so the result is the same.
    """
    x0, y0, x1, y1 = tokens.box
    width, height = x1 - x0, y1 - y0
    extents = {t: _extent(t) for t in tokens.tokens}

    def a_room(t: Token) -> tuple:
        """For how many T ``t + T`` stays in the box: the forward anchor has the most."""
        return ((x1 - extents[t][2] + 1) * (y1 - extents[t][3] + 1), t)

    def b_room(t: Token) -> tuple:
        """For how many T ``t - T`` stays in the box: the backward anchor has the most."""
        return ((extents[t][0] - x0 + 1) * (extents[t][1] - y0 + 1), t)

    a = max(tokens.tokens, key=a_room)
    b = max(tokens.tokens, key=b_room)
    fx, fy = x1 - extents[a][2], y1 - extents[a][3]  # a + T stays inside iff tx <= fx and ty <= fy
    bx, by = extents[b][0] - x0, extents[b][1] - y0  # b - T stays inside iff tx <= bx and ty <= by
    ca, cb = _token_class(a), _token_class(b)
    forward = {
        (extents[t][0] - extents[a][0], extents[t][1] - extents[a][1]) for t in tokens.tokens if _token_class(t) == ca
    }
    backward = {
        (extents[b][0] - extents[t][0], extents[b][1] - extents[t][1]) for t in tokens.tokens if _token_class(t) == cb
    }

    def offsets(t0: Token, sign: int) -> set[tuple[int, int]]:
        """The offsets from ``t0`` to the tokens of its class (``sign`` 1), or from them to ``t0`` (``sign`` -1)."""
        c0, (ex0, ey0, _, _) = _token_class(t0), extents[t0]
        return {
            (sign * (extents[t][0] - ex0), sign * (extents[t][1] - ey0)) for t in tokens.tokens if _token_class(t) == c0
        }

    extra = []  # (how far a shift keeps the anchor in the box across, and down; the offsets it may take)
    for t0 in [t for t in heapq.nlargest(EXTRA_ANCHORS + 1, tokens.tokens, key=a_room) if t != a][:EXTRA_ANCHORS]:
        extra.append((x1 - extents[t0][2], y1 - extents[t0][3], offsets(t0, 1)))
    for t0 in [t for t in heapq.nlargest(EXTRA_ANCHORS + 1, tokens.tokens, key=b_room) if t != b][:EXTRA_ANCHORS]:
        extra.append((extents[t0][0] - x0, extents[t0][1] - y0, offsets(t0, -1)))

    # Two-period rule: a central token shifted forwards stays in the box iff tx <= f_x and ty <= f_y, backwards iff
    # tx <= b_x and ty <= b_y; one of the two must hold.
    def off_middle(t: Token) -> tuple:
        """How far ``t`` is from the middle of the box, in the box's proportions."""
        across = abs(2 * extents[t][0] - x0 - x1) * max(height, 1)
        down = abs(2 * extents[t][1] - y0 - y1) * max(width, 1)
        return (max(across, down), t)

    central = heapq.nsmallest(CENTRAL_TOKENS, tokens.tokens, key=off_middle)
    reach = [(x1 - extents[t][2], y1 - extents[t][3], extents[t][0] - x0, extents[t][1] - y0) for t in central]
    most_x = min(max(f_x, b_x) for f_x, _, b_x, _ in reach)
    most_y = min(max(f_y, b_y) for _, f_y, _, b_y in reach)

    def allowed(t: tuple[int, int]) -> bool:
        tx, ty = t
        if not (0 <= tx <= width and 0 <= ty <= height) or t == (0, 0):
            return False
        if not all((tx <= f_x and ty <= f_y) or (tx <= b_x and ty <= b_y) for f_x, f_y, b_x, b_y in reach):
            return False
        if tx <= fx and ty <= fy and t not in forward:
            return False
        if tx <= bx and ty <= by and t not in backward:
            return False
        return all(tx > ex or ty > ey or t in shifts for ex, ey, shifts in extra)

    candidates = {t for t in forward | backward if allowed(t)}
    for ty in range(min(height, most_y) + 1):  # translations neither anchor constrains
        for tx in range(min(width, most_x) + 1):
            if (tx > fx or ty > fy) and (tx > bx or ty > by) and allowed((tx, ty)):
                candidates.add((tx, ty))
    return sorted(candidates, key=lambda t: (t[0] + t[1], t[1], t[0]))


def minimal_translation(tokens: TokenSet) -> tuple[int, int] | None:
    """The first translation that holds on the overlap and repeats every token, by ``tx + ty``, then ``ty``, then ``tx``.

    Exactly the same result as trying every ``(tx, ty)`` in that order; only
    the candidates the anchors leave are checked in full.
    """
    return next((t for t in _translation_candidates(tokens) if tokens.translation_holds(*t)), None)


def minimal_translations(tokens: TokenSet) -> tuple[tuple[int, int], ...]:
    """All minimal independent translations: the minimal one, then the first after it not parallel to it.

    In the plane at most two translations are independent. The second is the
    first translation in the same order whose direction differs from the
    first's (a non-zero cross product), so a pattern periodic in two
    directions reports both.
    """
    found: list[tuple[int, int]] = []
    for t in _translation_candidates(tokens):
        if found and found[0][0] * t[1] - found[0][1] * t[0] == 0:
            continue  # parallel to the first: a multiple of it, or of a common period
        if tokens.translation_holds(*t):
            found.append(t)
            if len(found) == 2:
                break
    return tuple(found)


def point_candidates(box: Box) -> list[Isometry]:
    """The only mirror and rotation of each kind that can map a set with this box onto itself."""
    x0, y0, x1, y1 = box
    sx, sy = x0 + x1, y0 + y1
    square = x1 - x0 == y1 - y0
    candidates = [rot180(sx, sy)]
    if square:
        candidates += [rot90(sx, sy), rot270(sx, sy)]
    candidates += [mirror_v(sx), mirror_h(sy)]
    if square:
        candidates += [mirror_diag_bs(x0 - y0), mirror_diag_fs(x0 + y1)]
    return candidates


@dataclass(frozen=True, slots=True)
class Detected:
    """What detection found on one token set."""

    translations: tuple[Isometry, ...]  # the minimal independent translations, in search order
    points: tuple[Isometry, ...]  # mirrors and rotations, in kind order

    @property
    def all(self) -> tuple[Isometry, ...]:
        return self.translations + self.points


def detect(tokens: TokenSet | None) -> Detected:
    if tokens is None:
        return Detected((), ())
    translations = tuple(translate(*t) for t in minimal_translations(tokens))
    points = tuple(g for g in point_candidates(tokens.box) if tokens.holds_exactly(g))
    return Detected(translations, points)


def _linear_closure(linears: Iterable[tuple[int, int, int, int]]) -> set[tuple[int, int, int, int]]:
    def mul(p: tuple[int, int, int, int], q: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
        return compose(Isometry(*p, 0, 0), Isometry(*q, 0, 0)).linear

    group = {IDENTITY.linear}
    frontier = list(group)
    gens = list(linears)
    while frontier:
        nxt = []
        for p in frontier:
            for g in gens:
                q = mul(p, g)
                if q not in group:
                    group.add(q)
                    nxt.append(q)
        frontier = nxt
    return group


#: Order in which point generators are tried as primitive: a quarter turn
#: generates the half turn, two mirrors generate the half turn.
_PRIMITIVE_ORDER = (
    GeneratorKind.ROT90, GeneratorKind.ROT270, GeneratorKind.MIRROR_V, GeneratorKind.MIRROR_H,
    GeneratorKind.MIRROR_DIAG_BS, GeneratorKind.MIRROR_DIAG_FS, GeneratorKind.ROT180,
)


def primitive_points(points: Sequence[Isometry]) -> list[Isometry]:
    """The mirrors and rotations not generated by the others (they all fix the box centre)."""
    by_kind = {kind_of(g): g for g in points}
    accepted: list[Isometry] = []
    for kind in _PRIMITIVE_ORDER:
        g = by_kind.get(kind)
        if g is not None and g.linear not in _linear_closure(a.linear for a in accepted):
            accepted.append(g)
    return sorted(accepted, key=lambda g: _KIND_INDEX[kind_of(g)])  # type: ignore[index]


_INVOLUTIONS = (
    GeneratorKind.ROT180, GeneratorKind.MIRROR_V, GeneratorKind.MIRROR_H,
    GeneratorKind.MIRROR_DIAG_BS, GeneratorKind.MIRROR_DIAG_FS,
)


def composite_partners(tokens: TokenSet, found: Detected, t: Isometry) -> list[Isometry]:
    """The involutions ``g`` for which the translation ``t`` after ``g`` is again a symmetry of ``g``'s kind.

    Then ``t`` is the product of two point symmetries, and its fundamental
    domain holds a motif and its image under ``g``: more than one primitive motif.
    """
    partners = []
    for g in found.points:
        kind = kind_of(g)
        if kind in _INVOLUTIONS:
            h = compose(t, g)
            if kind_of(h) is kind and tokens.holds_on_overlap(h):
                partners.append(g)
    return partners


# -- bands --------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Band:
    band_id: str
    y_range: tuple[int, int]  # cell rows y0 <= y < y1
    x_range: tuple[int, int]  # cell columns x0 <= x < x1
    tokens: tuple[Token, ...]

    def contains(self, x: int, y: int) -> bool:
        return self.y_range[0] <= y < self.y_range[1] and self.x_range[0] <= x < self.x_range[1]


def _runs(marked: Iterable[int]) -> list[tuple[int, int]]:
    """Maximal runs ``[a, b)`` of consecutive marked integers, in order."""
    runs: list[tuple[int, int]] = []
    for k in sorted(set(marked)):
        if runs and runs[-1][1] == k:
            runs[-1] = (runs[-1][0], k + 1)
        else:
            runs.append((k, k + 1))
    return runs


def _repeats(tokens: Sequence[Token], palette: Sequence[str]) -> bool:
    """Whether the tokens, or the tokens of one colour, have a translation."""
    layers = [tokens] + [[t for t in tokens if token_colour(t) == c] for c in palette]
    return any(found.translations for found in (detect(TokenSet.of(layer)) for layer in layers if layer))


def _split(project: Project) -> tuple[tuple[Band, ...], bool]:
    """The bands, and whether a single band of rows was split at its empty columns."""
    tokens = pattern_tokens(project)
    palette = [c.id for c in project.colours]
    rows = _runs(r for token in tokens for r in token_rows(token, project.height))
    rects: list[tuple[tuple[int, int], tuple[int, int]]] = []
    if len(rows) == 1 and not _repeats(tokens, palette):
        columns = _runs(c for t in tokens for c in token_columns(t, project.width))
        parts = [[t for t in tokens if x0 <= min(token_columns(t, project.width)) < x1] for x0, x1 in columns]
        if len(columns) > 1 and any(_repeats(part, palette) for part in parts):
            rects = [(rows[0], run) for run in columns]
    by_columns = bool(rects)
    if not by_columns:
        for y0, y1 in rows:
            inside = [t for t in tokens if y0 <= min(token_rows(t, project.height)) < y1]
            marked = [c for t in inside for c in token_columns(t, project.width)]
            rects.append(((y0, y1), (min(marked), max(marked) + 1)))
    members: list[list[Token]] = [[] for _ in rects]
    for token in tokens:
        row, column = min(token_rows(token, project.height)), min(token_columns(token, project.width))
        k = next(i for i, ((y0, y1), (x0, x1)) in enumerate(rects) if y0 <= row < y1 and x0 <= column < x1)
        members[k].append(token)
    bands = tuple(
        Band(f"band_{i}", y_range, x_range, tuple(m)) for i, ((y_range, x_range), m) in enumerate(zip(rects, members))
    )
    return bands, by_columns


def split_into_bands(project: Project) -> tuple[Band, ...]:
    """Maximal runs of non-empty rows, top to bottom, or strips of columns (amendment 9).

    A single band of rows that does not repeat, though one of its runs of
    non-empty columns does, is split at its empty columns. Each token goes to
    the band of its first row, and then of its first column; a band's
    ``x_range`` is the run of columns its tokens mark. Bands are not split
    further into connected components.
    """
    return _split(project)[0]


# -- repeats kept with the project ---------------------------------------------


@dataclass(frozen=True, slots=True)
class DeclaredRepeat:
    """A repeat kept with the project, as generators for the blocks inside it (amendment 13)."""

    number: int  # from 1, in the project's order
    repeat: Repeat
    generators: tuple[Generator, ...]

    def covers(self, cells: Iterable[Cell]) -> bool:
        """Whether every cell lies inside the repeat: the part and its copies, in its rows (columns)."""
        r = self.repeat
        across = r.axis is RepeatAxis.ACROSS
        for x, y in cells:
            along, cross = (x, y) if across else (y, x)
            if not (r.extent[0] <= 2 * along + 1 <= r.extent[1] and r.band[0] <= cross <= r.band[1]):
                return False
        return True

    def images(self) -> list[tuple[str, Isometry]]:
        """Every move the repeat implies inside its extent, named: translations by each multiple of its period,
        and for a flipped repeat the mirror at each turning line."""
        r = self.repeat
        across = r.axis is RepeatAxis.ACROSS
        period = r.span // 2 if r.kind is RepeatKind.CLEAN else r.span  # in cells
        reach = (r.extent[1] - r.extent[0]) // (2 * period) + 1
        out = []
        for k in range(-reach, reach + 1):
            if k:
                out.append((f"moved {k * period} cells", translate(k * period, 0) if across else translate(0, k * period)))
        for t in r.turning_lines():
            out.append((f"mirrored at {t / 2:g}", mirror_v(t) if across else mirror_h(t)))
        return out

    def describe(self) -> str:
        r = self.repeat
        unit = "column" if r.axis is RepeatAxis.ACROSS else "row"
        return f"repeat {self.number} ({r.kind.value}, every {r.span / 2:g} {unit}s)"


def declared_repeats(project: Project) -> tuple[DeclaredRepeat, ...]:
    """The generators of each repeat kept with the project, named ``repeat<n>_...``."""
    out = []
    for number, r in enumerate(project.repeats, start=1):
        across = r.axis is RepeatAxis.ACROSS
        if r.kind is RepeatKind.CLEAN:
            isos = [translate(r.span // 2, 0) if across else translate(0, r.span // 2)]
        else:
            isos = [translate(r.span, 0) if across else translate(0, r.span)]
            isos += [mirror_v(t) if across else mirror_h(t) for t in r.turning_lines()]
        generators = tuple(
            dataclasses.replace(g, id=f"repeat{number}_{g.id}") for g in (make_generator(iso) for iso in isos)
        )
        out.append(DeclaredRepeat(number, r, generators))
    return tuple(out)


# -- the whole analysis -------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SymmetryAnalysis:
    """Detected symmetry with what routing needs: the generators per band and colour."""

    info: SymmetryInfo
    bands: tuple[Band, ...]
    #: Per band: the generators of all its colours together.
    band_generators: tuple[tuple[Generator, ...], ...]
    #: Per band: for each colour, the generators only that colour layer has.
    layer_generators: tuple[dict[str, tuple[Generator, ...]], ...]
    #: Repeats kept with the project, with their generators (amendment 13).
    declared: tuple[DeclaredRepeat, ...] = ()

    def band_index(self, cell: Cell) -> int | None:
        return next((i for i, band in enumerate(self.bands) if band.contains(*cell)), None)

    def applicable(self, cell: Cell, colour_id: str) -> tuple[Generator, ...]:
        """Generators for routing a block of ``colour_id`` whose first cell is ``cell``.

        The band's all-colour generators, the whole pattern's (those of all
        colours, then this colour layer's) and the band's colour layer's, each
        geometry once (the first kept), in canonical order.
        """
        i = self.band_index(cell)
        candidates: list[Generator] = []
        if i is not None:
            candidates += self.band_generators[i]
        candidates += [g for g in self.info.global_generators if g.colour_id in (None, colour_id)]
        if i is not None:
            candidates += self.layer_generators[i].get(colour_id, ())
        seen: set = set()
        chosen: list[Generator] = []
        for g in candidates:
            if g.geometry not in seen:
                seen.add(g.geometry)
                chosen.append(g)
        return tuple(sorted(chosen, key=lambda g: (_KIND_INDEX[g.kind], g.vector or (), g.axis or (), g.id)))

    def for_block(self, cells: Sequence[Cell], colour_id: str) -> tuple[Generator, ...]:
        """:meth:`applicable`, then the generators of every kept repeat the block lies wholly inside.

        A kept repeat's generator whose geometry a detected one has already is left out.
        """
        chosen = list(self.applicable(cells[0], colour_id))
        seen = {g.geometry for g in chosen}
        for declared in self.declared:
            if declared.covers(cells):
                for g in declared.generators:
                    if g.geometry not in seen:
                        seen.add(g.geometry)
                        chosen.append(g)
        return tuple(chosen)


def _generators(found: Detected, colour_id: str | None = None) -> tuple[Generator, ...]:
    return tuple(make_generator(g, colour_id) for g in found.all)


def _cells_image(iso: Isometry, cells: Iterable[Cell]) -> frozenset[Cell]:
    return frozenset(iso.cell(c) for c in cells)


def analyse_symmetry(project: Project) -> SymmetryAnalysis:
    """Detect the symmetry of every band, colour layer and the whole pattern."""
    palette = [c.id for c in project.colours]
    bands, by_columns = _split(project)
    all_tokens = pattern_tokens(project)
    global_found = detect(TokenSet.of(all_tokens))
    global_generators = _generators(global_found)
    if by_columns:
        # The band of rows would have had the whole pattern's colour-layer generators: keep them (amendment 9).
        whole_geometries = {g.geometry for g in global_generators}
        global_layers: list[Generator] = []
        for colour_id in palette:
            layer = TokenSet.of(t for t in all_tokens if token_colour(t) == colour_id)
            if layer is not None:
                found = _generators(detect(layer), colour_id)
                global_layers += [g for g in found if g.geometry not in whole_geometries]
        global_generators += tuple(sorted(global_layers, key=lambda g: generator_order(g, palette)))

    band_generators: list[tuple[Generator, ...]] = []
    layer_generators: list[dict[str, tuple[Generator, ...]]] = []
    partial: list[dict] = []
    for band in bands:
        tokens = TokenSet.of(band.tokens)
        assert tokens is not None
        found = detect(tokens)
        own = _generators(found)
        geometries = {g.geometry for g in own}
        layers: dict[str, tuple[Generator, ...]] = {}
        for colour_id in palette:
            layer = TokenSet.of(t for t in band.tokens if token_colour(t) == colour_id)
            if layer is None:
                continue
            extra = tuple(g for g in _generators(detect(layer), colour_id) if g.geometry not in geometries)
            if extra:
                layers[colour_id] = extra
        band_generators.append(own)
        layer_generators.append(layers)

        # The composite translation is the first reported translation that is a product of point symmetries.
        composite, partners = next(
            ((t, ps) for t in found.translations if (ps := composite_partners(tokens, found, t))), (None, [])
        )
        layer_all = [g for gs in layers.values() for g in gs]
        detected = sorted(list(own) + layer_all, key=lambda g: generator_order(g, palette))
        partial.append(
            dict(
                band_id=band.band_id,
                y_range=band.y_range,
                x_range=band.x_range,
                primitive_generators=_generators(Detected(found.translations, tuple(primitive_points(found.points)))),
                composite_translation=make_generator(composite) if composite is not None else None,
                motif_repeat_type=(
                    MotifRepeatType.FRONT_BACK if any(g.sign == -1 for g in partners) else MotifRepeatType.FRONT_FRONT
                ),
                route_copy_generators=tuple(g for g in detected if g.orientation_sign == 1),
                re_solve_generators=tuple(g for g in detected if g.orientation_sign == -1),
            )
        )

    analysis = SymmetryAnalysis(
        SymmetryInfo((), global_generators),
        bands,
        tuple(band_generators),
        tuple(layer_generators),
        declared_repeats(project),
    )
    self_symmetric: list[list[Block]] = [[] for _ in bands]
    for colour_id in colours_in_use(project):
        cross_blocks, _ = decompose(project, colour_id)
        for block in cross_blocks:
            i = analysis.band_index(block.cells[0])
            if i is None:
                continue
            cells = frozenset(block.cells)
            for g in analysis.applicable(block.cells[0], colour_id):
                if g.orientation_sign == -1 and _cells_image(generator_isometry(g), cells) == cells:
                    self_symmetric[i].append(block)
                    break
    band_infos = tuple(
        BandSymmetry(
            **fields,
            self_symmetric_components=tuple(b.id for b in sorted(blocks, key=lambda b: b.key)),
        )
        for fields, blocks in zip(partial, self_symmetric)
    )
    return dataclasses.replace(analysis, info=SymmetryInfo(band_infos, global_generators))


def detect_symmetry(project: Project) -> SymmetryInfo:
    """The symmetry of the pattern, per band and of the whole; the project is not changed."""
    return analyse_symmetry(project).info


# -- route copying ------------------------------------------------------------


@dataclass(slots=True)
class ColourPlan:
    """What symmetry decides for one colour before sequencing."""

    #: Fixed ports (one entry, one exit, a fixed route) by block id.
    ports: dict[str, BlockPorts]
    diagnostics: list[Diagnostic]
    copied: list[str]
    re_solved: list[str]


def transform_segment(segment: Segment, iso: Isometry) -> Segment:
    p1, p2 = iso.hole(segment.p1), iso.hole(segment.p2)
    cell, orientation = HolePair(p1, p2).diagonal_cell()
    return dataclasses.replace(segment, cell=cell, p1=p1, p2=p2, orientation=orientation)


def transform_items(
    items: Sequence[Segment | BacksideMove], iso: Isometry, grid: TravelGrid
) -> list[Segment | BacksideMove]:
    """A block route mapped through ``iso``; backside costs are recomputed on ``grid``."""
    return [
        transform_segment(item, iso) if isinstance(item, Segment) else grid.move(iso.hole(h) for h in item.path)
        for item in items
    ]


def _signature(items: Sequence[Segment | BacksideMove]) -> list[tuple]:
    out: list[tuple] = []
    for item in items:
        if isinstance(item, Segment):
            out.append(("segment", item.kind, item.role, item.orientation, item.colour_id))
        else:
            kinds = tuple(step_kind(a, b) for a, b in zip(item.path, item.path[1:]))
            out.append(("move", kinds))
    return out


def _step_costs(items: Sequence[Segment | BacksideMove]) -> list[tuple[int, ...]]:
    """The integer step costs of each move: these depend on the stitches around a block, not only on its shape."""
    return [item.step_costs for item in items if isinstance(item, BacksideMove)]


def _copy_problems(
    target: Block, original: Sequence[Segment | BacksideMove], copy: Sequence[Segment | BacksideMove]
) -> list[str]:
    problems: list[str] = []
    cells = [item.cell for item in copy if isinstance(item, Segment)]
    if sorted(set(cells)) != sorted(target.cells) or len(cells) != 2 * len(target.cells):
        problems.append("the copied segments do not cover the block's cells, two diagonals each")
    if _signature(copy) != _signature(original):
        problems.append("roles, over-diagonal, move lengths or move kinds differ from the representative's")
    return problems


def _describe_path(path: Sequence[Generator]) -> str:
    return " then ".join(g.id for g in path) if path else "identity"


#: The entry and exit each block gets when its colour is sequenced without symmetry, by block id.
PreferredPorts = Mapping[str, tuple[Entry, Hole]]


def plan_colour(
    project: Project,
    colour_id: str,
    analysis: SymmetryAnalysis,
    grid: TravelGrid,
    preferred: Callable[[], PreferredPorts] | None = None,
) -> ColourPlan:
    """Orbits of this colour's full-cross blocks under +1 generators, their copied routes, and -1 relations.

    A copied orbit's representative is worked from its first entry to that
    entry's default exit, and an orbit is copied only if that route is exact.
    With ``preferred`` (called at most once, and only if some orbit has
    copies) it is worked instead from the entry to the exit it gets when the
    colour is sequenced without symmetry, if that route is exact too
    (amendment 8). Either way the same orbits are copied, unless a copy fails
    its checks (``symmetry_copy_invalid``). A block whose copied moves would
    cost differently, because the stitches around it differ, is solved on its
    own instead (``symmetry_copy_skipped``, amendment 13).
    """
    over = project.route_settings.over_diagonal
    blocks, _ = decompose(project, colour_id)
    by_cells = {frozenset(b.cells): b for b in blocks}
    generators = {b.id: analysis.for_block(b.cells, colour_id) for b in blocks}
    isometries = {g.id: generator_isometry(g) for gs in generators.values() for g in gs}

    def images(block: Block, sign: int):
        """(generator path step, isometry, image block) for each applicable generator of this sign."""
        for g in generators[block.id]:
            if g.orientation_sign != sign:
                continue
            iso = isometries[g.id]
            steps = [(g, iso)]
            if g.kind is GeneratorKind.TRANSLATE:
                steps.append((g, iso.inverse()))
            for gen, step in steps:
                target = by_cells.get(_cells_image(step, block.cells))
                if target is not None and target.id != block.id:
                    yield gen, step, target

    # +1 orbits by breadth-first search from the first block in canonical order.
    orbit_of: dict[str, int] = {}
    orbits: list[list[tuple[Block, Isometry, tuple[Generator, ...]]]] = []
    for block in blocks:
        if block.id in orbit_of:
            continue
        orbit_of[block.id] = len(orbits)
        members = [(block, IDENTITY, ())]
        i = 0
        while i < len(members):
            current, to_current, path = members[i]
            for g, step, target in images(current, 1):
                if target.id not in orbit_of:
                    orbit_of[target.id] = len(orbits)
                    members.append((target, compose(step, to_current), path + (g,)))
            i += 1
        orbits.append(members)

    plan = ColourPlan({}, [], [], [])
    pending: list[tuple[Block, Block, Isometry, list[Segment | BacksideMove], list[Segment | BacksideMove]]] = []
    chosen: PreferredPorts | None = None
    for members in orbits:
        if len(members) < 2:
            continue
        rep = members[0][0]
        rep_ports = block_ports(rep, over)
        entry = rep_ports.first_entry
        items, problems = block_items(rep_ports, entry, entry.default_exit, grid)
        if problems:
            continue  # a chain that needed weighted travel: no exact route to copy
        if preferred is not None:
            if chosen is None:
                chosen = preferred()
            if rep.id in chosen:
                entry, exit_ = chosen[rep.id]
                # Only a port of the block itself: sequencing without symmetry can fold an ornament into a
                # block's route, and that route's entry is no entry of the block's own.
                if entry in rep_ports.entries and exit_ in entry.exits:
                    other, other_problems = block_items(rep_ports, entry, exit_, grid)
                    if not other_problems:
                        items = other
        described, skipped, copies = [], [], []
        for target, iso, path in members[1:]:
            copy = transform_items(items, iso, grid)
            problems_found = _copy_problems(target, items, copy)
            if kind_of(iso) is GeneratorKind.TRANSLATE:
                free = block_ports(target, over)
                first, last = copy[0], copy[-1]
                ok = any(e.hole == first.p1 and last.p2 in e.exits for e in free.entries)
                if not ok:
                    problems_found.append(
                        f"the translated entry {first.p1} and exit {last.p2} are not ports of the block"
                    )
            if problems_found:
                raise RoutingError(
                    "symmetry_copy_invalid",
                    f"copying block {rep.id} to block {target.id} by {_describe_path(path)}: "
                    + "; ".join(problems_found),
                )
            if _step_costs(copy) != _step_costs(items):
                skipped.append(f"{target.id} by {_describe_path(path)}")
                continue
            copies.append((target, iso, copy))
            described.append(f"{target.id} by {_describe_path(path)}")
        if skipped:
            plan.diagnostics.append(
                Diagnostic(
                    Severity.INFO,
                    "symmetry_copy_skipped",
                    f"block {rep.id} ({colour_id}): not copied to {len(skipped)} block(s) whose surrounding"
                    f" stitches make the same moves cost differently, so each is solved on its own:"
                    f" {', '.join(skipped)}",
                )
            )
        if not copies:
            continue
        plan.ports[rep.id] = fixed_ports(rep, over, items)
        for target, iso, copy in copies:
            pending.append((rep, target, iso, items, copy))
            plan.ports[target.id] = fixed_ports(target, over, copy)
            plan.copied.append(target.id)
        plan.diagnostics.append(
            Diagnostic(
                Severity.INFO,
                "symmetry_copied",
                f"block {rep.id} ({colour_id}): route copied to {len(described)} block(s): {', '.join(described)}",
            )
        )

    if pending:
        _validate_copies(project, colour_id, pending, grid)

    # -1 relations between different orbits: every orbit after the first of a class is re-solved.
    parent = list(range(len(orbits)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    relation: dict[int, tuple[str, Generator]] = {}
    for block in blocks:
        for g, _, target in images(block, -1):
            a, b = orbit_of[block.id], orbit_of[target.id]
            if a == b:
                continue
            relation.setdefault(a, (target.id, g))
            relation.setdefault(b, (block.id, g))
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[max(ra, rb)] = min(ra, rb)
    for index, members in enumerate(orbits):
        if index not in relation or find(index) == index:
            continue
        rep = members[0][0]
        other, g = relation[index]
        plan.re_solved.append(rep.id)
        plan.diagnostics.append(
            Diagnostic(
                Severity.INFO,
                "symmetry_resolved",
                f"block {rep.id} ({colour_id}) is related to block {other} by {g.id} (orientation sign -1):"
                " solved on its own, not copied",
            )
        )
    return plan


def repeat_diagnostics(project: Project, analysis: SymmetryAnalysis) -> list[Diagnostic]:
    """A ``repeat_not_followed`` warning per kept repeat whose full crosses no longer follow it.

    Every cell of the part repeated (stitched or empty, in the repeat's rows or columns) must look the same, a full
    cross of the same colour or empty, wherever the repeat puts a copy of it on the grid and inside the repeat:
    moved by each multiple of its period, and for a flipped repeat mirrored at each turning line. Ornaments are
    not compared: the router never copies them.
    """
    out = []
    for declared in analysis.declared:
        r = declared.repeat
        across = r.axis is RepeatAxis.ACROSS
        length = project.width if across else project.height
        images = declared.images()
        differ: list[tuple[Cell, str]] = []
        for along in range(length):
            if not r.start <= 2 * along + 1 <= r.end:
                continue
            for cross in range(r.band[0], r.band[1] + 1):
                cell = (along, cross) if across else (cross, along)
                if not project.contains_cell(*cell):
                    continue
                colour = _colour_at(project, cell)
                for name, iso in images:
                    (image,) = _cells_image(iso, (cell,))
                    if (
                        project.contains_cell(*image)
                        and declared.covers((image,))
                        and _colour_at(project, image) != colour
                    ):
                        differ.append((image, name))
        if differ:
            places = sorted(set(cell for cell, _ in differ), key=lambda c: (c[1], c[0]))
            (x, y), name = min(differ, key=lambda d: (d[0][1], d[0][0]))
            out.append(
                Diagnostic(
                    Severity.WARNING,
                    "repeat_not_followed",
                    f"{declared.describe()}: {len(places)} cell(s) differ from the part repeated (first: column"
                    f" {x + 1}, row {y + 1}, the part {name}); routes are copied only where the stitches follow"
                    " the repeat",
                )
            )
    return out


def _colour_at(project: Project, cell: Cell) -> str | None:
    found = project.cell_at(*cell)
    return None if found is None else found.colour_id


def _validate_copies(project: Project, colour_id: str, pending, grid: TravelGrid) -> None:
    """Every copied block route, checked against every route invariant (one thread each)."""
    threads = []
    for _, _, _, _, copy in pending:
        moves = [m for m in copy if isinstance(m, BacksideMove)]
        breakdown = sum((grid.breakdown(m.path) for m in moves), CostBreakdown())
        threads.append(Thread(colour_id, tuple(copy), breakdown))
    issues = validate_route(project, Route(tuple(threads)), require_complete=False)
    if issues:
        issue = issues[0]
        rep, target = pending[issue.thread_index or 0][0], pending[issue.thread_index or 0][1]
        raise RoutingError(
            "symmetry_copy_invalid",
            f"copying block {rep.id} to block {target.id} gives an invalid route: {issue.message}",
        )


def seam_diagnostic(
    previous: Block, previous_exit: Hole, block: Block, entry: Hole, path: Sequence[Hole] | None, over: Diagonal
) -> Diagnostic | None:
    """A ``symmetry_seam_nonunit`` warning when a symmetry-fixed seam is not one orthogonal step but could be.

    ``path`` is the travel used (``None`` for a thread break).
    """
    if path is not None and len(path) == 2 and step_kind(path[0], path[1]) is StepKind.ORTHOGONAL:
        return None
    exits = block_ports(previous, over).all_exits
    entries = [e.hole for e in block_ports(block, over).entries]
    if not any(step_kind(x, e) is StepKind.ORTHOGONAL for x in exits for e in entries):
        return None
    how = "a thread break" if path is None else f"{len(path) - 1} travel step(s)"
    return Diagnostic(
        Severity.WARNING,
        "symmetry_seam_nonunit",
        f"seam from block {previous.id} to block {block.id}: symmetry fixed their ports, and {previous_exit}"
        f" to {entry} takes {how} where the free ports allow one orthogonal step",
    )


__all__ = [
    "Band",
    "ColourPlan",
    "DeclaredRepeat",
    "IDENTITY",
    "Isometry",
    "SymmetryAnalysis",
    "TokenSet",
    "analyse_symmetry",
    "compose",
    "declared_repeats",
    "detect",
    "detect_symmetry",
    "generator_isometry",
    "kind_of",
    "make_generator",
    "minimal_translation",
    "minimal_translations",
    "mirror_diag_bs",
    "mirror_diag_fs",
    "mirror_h",
    "mirror_v",
    "PreferredPorts",
    "pattern_tokens",
    "plan_colour",
    "repeat_diagnostics",
    "point_candidates",
    "primitive_points",
    "rot180",
    "rot270",
    "rot90",
    "seam_diagnostic",
    "split_into_bands",
    "token_columns",
    "token_rows",
    "transform_items",
    "transform_token",
    "translate",
]
