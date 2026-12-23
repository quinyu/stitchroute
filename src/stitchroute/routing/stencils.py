"""Stencil chains: a flipped open repeat worked one stencil at a time, turned around at every mirror line (SPEC
amendment 19).

A flipped repeat mirrors its part at lines through the middle of a column (or along a grid line), half a period
apart: the part between two of them, from half to half, is the stencil. For each colour, the crosses of one stencil
are worked as a path from one mirror line to the next, and the next stencil is worked as the same path mirrored and
worked backwards. Mirroring alone would lay the top diagonal first; working backwards lays the under diagonal first
again, so every cross is right and every move costs what its mirror image does. The band is stitched stencil by
stencil, turning round at each mirror line, and can stop at any of them.

**Pivots.** A cross on a mirror line is its own mirror image, so the stencil and the one turned around can share one
of them: the stencil's path ends on it and the next one's starts from it, and it is stitched once, entered from one
side and left to the other. That cross, the pivot, is the turn. Where a colour has no cross on the line (or a turn
through another costs less), the turn is a move from the stencil's last cross to its mirror image, across the line.
Other crosses of the colour on a mirror line are stitched by the stencil as drawn and skipped by the one turned
around, whose path goes straight on (each is in both stencils, half in each, and must be stitched once).

**The path.** A part of the band whose crosses moves can join within a stencil is a strip with a chain of its own.
For each pair of pivots tried (any cross on the line, the ones nearest the middle of the band first, or none), the
stencil's other crosses are ordered by a nearest-neighbour path and local search (:func:`.chains._improve`), each move
counting twice (in the stencil and in the one turned around) and each turn once; the crosses on the lines that are
not pivots are then put where they cost least. The cheapest chain per period is kept, preferring turns none of whose
back steps lies on another back step of the band. Along a bar both directions are tried; round a frame a strip goes
clockwise.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator, Set as AbstractSet
from dataclasses import dataclass

from stitchroute.core.geometry import Corner, Hole, HolePair
from stitchroute.core.model import Project, RepeatAxis

from . import perfect
from .blocks import BlockPorts
from .chains import _improve
from .periodic import MAX_LANE_CROSSES, PeriodicBand, clockwise, run_block
from .travel import TravelGrid

Cell = tuple[int, int]

#: Pivots tried on each mirror line (the crosses nearest the middle of the band first), besides none.
MAX_PIVOTS = 3
#: Of every pair of pivots and direction, this many of the cheapest first paths are improved.
MAX_IMPROVED = 16
#: Of all the chains found for a strip, this many of the cheapest have their turns found again if they double a
#: back step.
MAX_REROUTED = 6
#: Limit on rounds of moving the crosses on the lines that are not pivots.
MAX_EXTRA_ROUNDS = 20


@dataclass(frozen=True, slots=True)
class Move:
    """A move from one cross to the next: left at ``exit``, the next entered at ``entry``; ``path`` ``None`` for a
    thread break (``cost`` then ``thread_break_cost``)."""

    exit: Corner
    entry: Corner
    cost: int
    path: tuple[Hole, ...] | None

    @property
    def brk(self) -> bool:
        return self.path is None


@dataclass(frozen=True, slots=True)
class StencilChain:
    """One strip's chain over a period: the stencil as drawn, then the stencil turned around.

    ``moves[i]`` leads from ``cells[i]`` to the next cross; the last one to ``cells[0]`` a period on (``d``
    periods along the axis). ``cells[:turned]`` are the stencil as drawn, from ``start_line`` to ``end_line``
    (half cells along the axis, in the band's window); ``pivots`` are the crosses it turns on there, if any.
    """

    d: int
    start_line: int
    end_line: int
    cells: tuple[Cell, ...]
    moves: tuple[Move, ...]
    turned: int
    pivots: tuple[Cell | None, Cell | None]
    cost: int  # per period: the moves, a thread break at thread_break_cost, and one step inside every cross
    doubled: int  # back steps of a period on another back step of the band
    turns_doubled: int  # turns of a period (two) with a back step on another one


@dataclass(frozen=True, slots=True)
class StencilChains:
    colour_id: str
    chains: tuple[StencilChain, ...]
    period: int
    period_cost: int
    crosses: int
    doubled: int
    turns_doubled: int

    @property
    def breaks(self) -> int:
        return sum(m.brk for c in self.chains for m in c.moves)

    @property
    def turns(self) -> int:
        return 2 * len(self.chains)

    @property
    def pivot_turns(self) -> int:
        return sum(p is not None for c in self.chains for p in c.pivots)


def solve_stencils(band: PeriodicBand, colour_id: str) -> StencilChains | None:
    """The stencil chains of ``colour_id``'s full crosses in the endless band of a flipped repeat, or ``None`` if
    the band is not flipped or the colour has no full crosses in it (or too many in a stencil)."""
    if band.mirror is None:
        return None
    solver = _Stencils(band, colour_id)
    if not solver.cells or len(solver.cells) > MAX_LANE_CROSSES:
        return None
    chains = []
    for strip in solver.strips():
        turn = clockwise(band, strip)
        found = [chain for d in ((turn,) if turn else (1, -1)) for chain in solver.chains(strip, d)]

        def rank(chain: StencilChain) -> tuple:
            return (chain.cost, -sum(q is not None for q in chain.pivots), chain.doubled, chain.d != 1)

        found.sort(key=rank)
        finished = [solver.rerouted(chain) for chain in found[:MAX_REROUTED]]
        if all(c.turns_doubled for c in finished):
            # A turn on another back step only if there is no other: the first chain further on without one.
            for chain in found[MAX_REROUTED:]:
                chain = solver.rerouted(chain)
                if not chain.turns_doubled:
                    finished.append(chain)
                    break
        chains.append(min(finished, key=lambda c: (c.turns_doubled > 0, *rank(c))))
    chains.sort(key=lambda c: (c.cells[0][1], c.cells[0][0]))
    crosses = sum(len(c.cells) for c in chains)
    return StencilChains(
        colour_id,
        tuple(chains),
        band.period,
        sum(c.cost for c in chains),
        crosses,
        sum(c.doubled for c in chains),
        sum(c.turns_doubled for c in chains),
    )


class _Stencils:
    """One stencil of a colour in the band's window, between two mirror lines, and the moves between crosses."""

    def __init__(self, band: PeriodicBand, colour_id: str) -> None:
        assert band.mirror is not None
        self.band = band
        window = band.window
        self.settings = settings = window.route_settings
        self.limit = settings.thread_break_cost
        self.over_c = perfect.over_corners(settings.over_diagonal)
        self.under_c = perfect.under_corners(settings.over_diagonal)
        self.grid = TravelGrid.for_project(window)
        p = band.period
        # The first mirror line at or after the period solved, and the next one.
        j = -((band.mirror - 2 * band.window_start) // p)  # ceil((2 * window_start - mirror) / p)
        self.lines = (band.mirror + j * p, band.mirror + (j + 1) * p)
        low, high = self.lines
        self.cells = sorted(
            (
                c.position
                for c in window.cells
                if c.colour_id == colour_id
                and band.in_band(c.position)
                and low <= 2 * band.along(c.position) + 1 <= high
            ),
            key=lambda c: (band.along(c), band.across(c)),
        )
        self._moves: dict[tuple[Cell, Cell], Move | None] = {}

    # -- geometry

    def on_line(self, cell: Cell, line: int) -> bool:
        return 2 * self.band.along(cell) + 1 == line

    def mirror(self, cell: Cell, line: int) -> Cell:
        x, y = cell
        return (line - x - 1, y) if self.band.axis is RepeatAxis.ACROSS else (x, line - y - 1)

    def mirror_hole(self, hole: Hole, line: int) -> Hole:
        return Hole(line - hole.x, hole.y) if self.band.axis is RepeatAxis.ACROSS else Hole(hole.x, line - hole.y)

    def mirror_corner(self, corner: Corner) -> Corner:
        return Corner(corner.value ^ (1 if self.band.axis is RepeatAxis.ACROSS else 2))

    def mirrored(self, move: Move, line: int) -> Move:
        """The mirror image of ``move`` worked backwards: from the mirror image of the cross it enters to the mirror
        image of the cross it leaves."""
        if move.path is None:
            return Move(self.mirror_corner(move.entry), self.mirror_corner(move.exit), move.cost, None)
        path = tuple(self.mirror_hole(h, line) for h in reversed(move.path))
        cost = self.grid.breakdown(path).total
        return Move(self.mirror_corner(move.entry), self.mirror_corner(move.exit), cost, path)

    def shifted(self, cell: Cell, k: int) -> Cell:
        return self.band.shifted(cell, k)

    # -- moves

    def move(self, a: Cell, b: Cell) -> Move | None:
        """The cheapest move from cross ``a`` to cross ``b`` that is not a thread break, or ``None``."""
        key = (a, b)
        if key in self._moves:
            return self._moves[key]
        best = None
        for exit_ in self.over_c:
            search = self.grid.search((exit_.hole(*a),), self.limit)
            for entry in self.under_c:
                hole = entry.hole(*b)
                cost = search.cost(hole)
                if cost is None:
                    continue
                length = search.length(hole)
                assert length is not None
                if self.settings.breaks_thread(cost, length):
                    continue
                candidate = (cost, exit_.value, entry.value)
                if best is None or candidate < best[0]:
                    path = search.path(hole)
                    assert path is not None
                    best = (candidate, Move(exit_, entry, cost, path))
        found = None if best is None else best[1]
        self._moves[key] = found
        return found

    def cost(self, a: Cell, b: Cell) -> int:
        found = self.move(a, b)
        return self.limit if found is None else found.cost

    def link(self, a: Cell, b: Cell) -> Move:
        found = self.move(a, b)
        return found if found is not None else Move(self.over_c[0], self.under_c[0], self.limit, None)

    # -- strips

    def strips(self) -> list[list[Cell]]:
        """The stencil's crosses in groups that moves within the stencil join."""
        cells = self.cells
        parent = list(range(len(cells)))

        def root(i: int) -> int:
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for i, a in enumerate(cells):
            for j, b in enumerate(cells):
                if i < j and (self.move(a, b) is not None or self.move(b, a) is not None):
                    parent[root(i)] = root(j)
        groups: dict[int, list[Cell]] = {}
        for i, c in enumerate(cells):
            groups.setdefault(root(i), []).append(c)
        return sorted(groups.values(), key=lambda g: (self.band.along(g[0]), self.band.across(g[0])))

    # -- chains

    def chains(self, strip: list[Cell], d: int) -> list[StencilChain]:
        """The cheapest chains found for ``strip`` worked in direction ``d``, one for each pair of pivots improved."""
        start, end = self.lines if d == 1 else self.lines[::-1]
        band = self.band
        middle = (min(a for a, _ in band.cross) + max(b for _, b in band.cross) - 1) / 2  # the band's middle cell

        def pivots(line: int) -> list[Cell | None]:
            found = sorted((c for c in strip if self.on_line(c, line)), key=lambda c: (abs(band.across(c) - middle), c))
            return [*found[:MAX_PIVOTS], None]

        first = []
        for ps in pivots(start):
            for pe in pivots(end):
                if (ps is not None and ps == pe) or not self._nodes(strip, start, end, ps, pe):
                    continue
                order, a = self._first_path(strip, start, end, ps, pe)
                first.append((sum(a[x][y] for x, y in zip(order, order[1:] + order[:1])), ps or (), pe or (), order, a, ps, pe))
        first.sort(key=lambda t: t[:3])
        found = []
        for _, _, _, order, a, ps, pe in first[:MAX_IMPROVED]:
            order, _ = _improve(a, a, order, 2 * self.limit)
            nodes = self._nodes(strip, start, end, ps, pe)
            k = order.index(len(nodes))
            path = [nodes[i] for i in order[k + 1:] + order[:k]]
            path = self._place_extras(path, strip, start, end, ps, pe)
            found.append(self._chain(path, start, end, ps, pe, d))
        return found

    def _nodes(self, strip: list[Cell], start: int, end: int, ps: Cell | None, pe: Cell | None) -> list[Cell]:
        """The crosses a first path goes through: the pivots and the crosses on no mirror line."""
        core = [c for c in strip if not self.on_line(c, start) and not self.on_line(c, end)]
        return ([ps] if ps is not None else []) + core + ([pe] if pe is not None else [])

    def _first_path(
        self, strip: list[Cell], start: int, end: int, ps: Cell | None, pe: Cell | None
    ) -> tuple[list[int], list[list[int]]]:
        """A nearest-neighbour path through the pivots and the crosses on no line, as a ring through a node standing
        for the turns (the last index); and the ring's costs: each move twice, each turn once."""
        nodes = self._nodes(strip, start, end, ps, pe)
        n = len(nodes)
        big = 1000 * self.limit
        a = [[0] * (n + 1) for _ in range(n + 1)]
        for i, x in enumerate(nodes):
            for j, y in enumerate(nodes):
                a[i][j] = 2 * self.cost(x, y) if i != j else big
        for i, x in enumerate(nodes):
            if ps is not None:
                a[n][i] = 0 if x == ps else big
            else:
                a[n][i] = big if x == pe else self.cost(self.mirror(x, start), x)
            if pe is not None:
                a[i][n] = 0 if x == pe else big
            else:
                a[i][n] = big if x == ps else self.cost(x, self.mirror(x, end))
        a[n][n] = big
        if n == 1:
            return [n, 0], a
        order = [n]
        left = set(range(n))
        band = self.band
        last = n - 1 if pe is not None else None
        while left:
            here = order[-1]
            free = [q for q in left if q != last] or list(left)
            nxt = min(free, key=lambda q: (a[here][q], band.along(nodes[q]), band.across(nodes[q])))
            order.append(nxt)
            left.discard(nxt)
        return order, a

    def _place_extras(
        self, path: list[Cell], strip: list[Cell], start: int, end: int, ps: Cell | None, pe: Cell | None
    ) -> list[Cell]:
        """``path`` with the crosses on the lines that are not pivots put where they cost least: they are stitched
        in the stencil as drawn only, so only its own moves and turns change (the turns without a pivot start from
        and end at the mirror images of the first and last of the other crosses, which stay where they are)."""
        extras = [c for c in strip if (self.on_line(c, start) or self.on_line(c, end)) and c not in (ps, pe)]
        if not extras:
            return path
        path = list(path)
        # Where a turn without a pivot comes from and goes to, standing before and after the path.
        before = self.mirror(path[0], start) if ps is None else None
        after = self.mirror(path[-1], end) if pe is None else None
        cost = self.cost

        def neighbours(p: list[Cell], g: int) -> tuple[Cell | None, Cell | None]:
            return (p[g - 1] if g > 0 else before), (p[g] if g < len(p) else after)

        def link(a: Cell | None, b: Cell | None) -> int:
            return 0 if a is None or b is None else cost(a, b)

        def best_gap(p: list[Cell], q: Cell) -> tuple[int, int]:
            # Not before a pivot at the start nor after one at the end.
            found = None
            for g in range(1 if ps is not None else 0, len(p) + (0 if pe is not None else 1)):
                a, b = neighbours(p, g)
                delta = link(a, q) + link(q, b) - link(a, b)
                if found is None or delta < found[0]:
                    found = (delta, g)
            assert found is not None
            return found

        for q in sorted(extras, key=lambda c: (self.band.along(c), self.band.across(c))):
            _, g = best_gap(path, q)
            path.insert(g, q)
        for _ in range(MAX_EXTRA_ROUNDS):
            better = False
            for q in extras:
                i = path.index(q)
                a, b = neighbours(path, i), neighbours(path, i + 1)
                saved = link(a[0], q) + link(q, b[1]) - link(a[0], b[1])
                rest = path[:i] + path[i + 1:]
                delta, g = best_gap(rest, q)
                if delta < saved:
                    path, better = rest[:g] + [q] + rest[g:], True
            if not better:
                break
        return path

    def _chain(
        self, path: list[Cell], start: int, end: int, ps: Cell | None, pe: Cell | None, d: int
    ) -> StencilChain:
        """The chain over a period: the stencil along ``path``, then turned around, with its cost and doubles."""
        n = len(path)

        def pivot(i: int, c: Cell) -> bool:  # by place: one cross may be both ends of the path
            return (i == 0 and c == ps) or (i == n - 1 and c == pe)

        kept = [c for i, c in enumerate(path) if not ((self.on_line(c, start) or self.on_line(c, end)) and not pivot(i, c))]
        a_moves = [self.link(x, y) for x, y in zip(path, path[1:])]
        f_moves = [self.link(x, y) for x, y in zip(kept, kept[1:])]
        turned = [self.mirror(c, end) for c in reversed(kept)]
        b_moves = [self.mirrored(m, end) for m in reversed(f_moves)]
        cells = list(path)
        moves = list(a_moves)
        if turned[0] == cells[-1]:
            cells += turned[1:]
            moves += b_moves
        else:
            moves.append(self.link(cells[-1], turned[0]))
            cells += turned
            moves += b_moves
        following = self.shifted(cells[0], d)
        if len(cells) > 1 and cells[-1] == following:
            cells.pop()
        else:
            moves.append(self.link(cells[-1], following))
        assert len(moves) == len(cells)
        return self._made(d, start, end, cells, moves, n, (ps, pe))

    def _made(
        self, d: int, start: int, end: int, cells: list[Cell], moves: list[Move], n: int, pivots: tuple
    ) -> StencilChain:
        doubled, turns_doubled = self._doubles(cells, moves, _turns(n, len(cells), pivots))
        cost = sum(mv.cost for mv in moves) + len(cells)
        return StencilChain(d, start, end, tuple(cells), tuple(moves), n, pivots, cost, doubled, turns_doubled)

    def rerouted(self, chain: StencilChain) -> StencilChain:
        """``chain`` with each turn that doubles a back step found again where it can be (see :meth:`_reroute`)."""
        if not chain.turns_doubled:
            return chain
        cells, moves = list(chain.cells), list(chain.moves)
        turns = _turns(chain.turned, len(cells), chain.pivots)
        for turn in turns:
            moves = self._reroute(cells, moves, chain.d, turn, turns)
        return self._made(chain.d, chain.start_line, chain.end_line, cells, moves, chain.turned, chain.pivots)

    # -- back steps

    def _key(self, a: Hole, b: Hole) -> tuple[int, int, int, int]:
        """A back step between two holes, the same for all its copies along the endless band."""
        if (a.x, a.y) > (b.x, b.y):
            a, b = b, a
        p = self.band.period
        if self.band.axis is RepeatAxis.ACROSS:
            return (a.x % p, a.y, b.x - a.x, b.y - a.y)
        return (a.x, a.y % p, b.x - a.x, b.y - a.y)

    def _path_keys(self, path: tuple[Hole, ...] | None) -> list[tuple[int, int, int, int]]:
        return [] if path is None else [self._key(a, b) for a, b in zip(path, path[1:])]

    def _steps(self, cells: list[Cell], moves: list[Move]) -> tuple[list, list[list]]:
        """The step inside every cross of a period, and each move's steps (as :meth:`_key` gives them)."""
        inside = [
            self._key(perfect.other_corner(moves[i - 1].entry).hole(*cell), perfect.other_corner(moves[i].exit).hole(*cell))
            for i, cell in enumerate(cells)
        ]
        return inside, [self._path_keys(mv.path) for mv in moves]

    def _tally(self, cells: list[Cell], moves: list[Move]) -> tuple[Counter, list, list[list]]:
        """How often each back step of the endless band is made, and a period's steps."""
        inside, travel = self._steps(cells, moves)
        return Counter(inside + [st for path in travel for st in path]), inside, travel

    @staticmethod
    def _turn_steps(turn, inside: list, travel: list[list]) -> list:
        crosses, moved = turn
        return [inside[c] for c in crosses] + [st for i in moved for st in travel[i]]

    def _doubles(self, cells: list[Cell], moves: list[Move], turns) -> tuple[int, int]:
        """Back steps of a period on another back step of the band, and turns with such a step."""
        counted, inside, travel = self._tally(cells, moves)
        doubled = sum(n for n in counted.values() if n > 1)
        turns_doubled = sum(any(counted[st] > 1 for st in self._turn_steps(t, inside, travel)) for t in turns)
        return doubled, turns_doubled

    def _target(self, cells: list[Cell], i: int, d: int) -> Cell:
        """The cross move ``i`` leads to."""
        return cells[i + 1] if i + 1 < len(cells) else self.shifted(cells[0], d)

    def _reroute(self, cells: list[Cell], moves: list[Move], d: int, turn, turns) -> list[Move]:
        """``moves`` with the turn's travel found again, keeping off every other back step of the band, if any of
        its back steps lies on another one: at the least extra cost, each cross the turn goes through entered and
        left at any corners. The moves as they are if the turn doubles nothing or nothing better is found."""
        crosses, moved = turn
        if len(set(moved)) != len(moved) or any(moves[i].brk for i in moved):
            return moves
        counted, inside, travel = self._tally(cells, moves)
        if all(counted[st] == 1 for st in self._turn_steps(turn, inside, travel)):
            return moves
        others_of = [t for t in turns if t is not turn]

        def spoilt(c: Counter, w: list, tr: list[list]) -> int:
            return sum(any(c[st] > 1 for st in self._turn_steps(t, w, tr)) for t in others_of)

        base = sum(moves[i].cost for i in moved)
        best = None
        # Corners: the exit of the cross each move leaves and the entry of the one it reaches.
        for corners in _corner_choices(len(moved), self.over_c, self.under_c):
            trial = list(moves)
            for q, i in enumerate(moved):
                trial[i] = Move(*corners[q], 0, ())
            t_inside, t_travel = self._steps(cells, trial)
            blocked = set(st for c, st in enumerate(t_inside) if c not in crosses)
            blocked.update(st for i, path in enumerate(t_travel) if i not in moved for st in path)
            blocked.update(t_inside[c] for c in crosses)
            for q, i in enumerate(moved):
                exit_, entry = corners[q]
                found = self.grid.travel_avoiding(
                    exit_.hole(*cells[i]), entry.hole(*self._target(cells, i, d)), self.limit, _Blocked(self, blocked)
                )
                if found is None:
                    break
                keys = self._path_keys(found)
                cost = self.grid.breakdown(found).total
                if len(set(keys)) != len(keys) or self.settings.breaks_thread(cost, len(keys)):
                    break
                trial[i] = Move(exit_, entry, cost, found)
                blocked.update(keys)
            else:
                c2, w2, tr2 = self._tally(cells, trial)
                if any(c2[st] > 1 for st in self._turn_steps(turn, w2, tr2)):
                    continue
                key = (spoilt(c2, w2, tr2), sum(trial[i].cost for i in moved) - base, [(e.value, n.value) for e, n in corners])
                if best is None or key < best[0]:
                    best = (key, trial)
        if best is None or best[0][0] > spoilt(counted, inside, travel):
            return moves
        return best[1]


class _Blocked(AbstractSet[HolePair]):
    """The back steps travel keeps off: every copy along the endless band of the steps given."""

    def __init__(self, stencils: _Stencils, keys: set) -> None:
        self._stencils = stencils
        self._keys = keys

    def __contains__(self, step: object) -> bool:
        return isinstance(step, HolePair) and self._stencils._key(step.a, step.b) in self._keys

    def __len__(self) -> int:
        return len(self._keys)

    def __iter__(self) -> Iterator[HolePair]:
        raise TypeError("the steps kept off are endless: test them one at a time")


def _turns(n: int, m: int, pivots: tuple) -> list:
    """The two turns of a period of ``m`` crosses whose stencil as drawn is the first ``n``: for each, the crosses
    it turns on and the moves it is made of (into the pivot and out of it, or the one move across the line)."""
    ps, pe = pivots
    return [
        ((n - 1,), ((n - 2) % m, n - 1)) if pe is not None else ((), (n - 1,)),
        ((0,), (m - 1, 0)) if ps is not None else ((), (m - 1,)),
    ]


def _corner_choices(k: int, over_c: tuple[Corner, Corner], under_c: tuple[Corner, Corner]):
    """Every way to choose, for ``k`` moves, the over corner each leaves at and the under corner each enters at."""
    pairs = [(e, n) for e in over_c for n in under_c]
    if k == 1:
        return [(p,) for p in pairs]
    return [(p, q) for p in pairs for q in pairs]


# -- laying the chains along a project's copies ------------------------------------------------------------------------


def stencil_pieces(
    band: PeriodicBand, solved: StencilChains, project: Project, grid: TravelGrid
) -> tuple[list[BlockPorts], frozenset[Cell]]:
    """The runs of the chains inside the project's copies, as blocks routed in advance, and the cells they cover."""
    over = project.route_settings.over_diagonal
    limit = project.route_settings.thread_break_cost
    under_c, over_c = perfect.under_corners(over), perfect.over_corners(over)
    pieces: list[BlockPorts] = []
    covered: set[Cell] = set()
    for chain in solved.chains:
        d = chain.d
        alongs = [band.along(c) for c in chain.cells]
        p = band.period
        # Periods (in the chain's direction) that may put a cross into the copies.
        first = (band.lo - max(alongs)) // p - 1
        last = (band.hi - min(alongs)) // p + 1
        turns = range(first, last + 1) if d == 1 else range(-last, -first + 1)
        flat: list[tuple[Cell, Move]] = []
        for t in turns:
            dx, dy = band.shifted((0, 0), d * t)
            for cell, mv in zip(chain.cells, chain.moves):
                path = None if mv.path is None else tuple(Hole(h.x + dx, h.y + dy) for h in mv.path)
                flat.append(((cell[0] + dx, cell[1] + dy), Move(mv.exit, mv.entry, mv.cost, path)))

        def inside(cell: Cell) -> bool:
            return band.lo <= band.along(cell) < band.hi and band.in_band(cell)

        runs: list[list[int]] = []
        run: list[int] = []
        for q, (cell, mv) in enumerate(flat):
            if inside(cell):
                found = project.cell_at(*cell)
                if found is None or found.colour_id != solved.colour_id:
                    raise ValueError(f"the copies of the band do not match its window near {cell}: a bug")
                run.append(q)
                if not mv.brk:
                    continue
            if run:
                runs.append(run)
                run = []
        if run:
            runs.append(run)
        for done in runs:
            pieces.append(_run(flat, done, solved.colour_id, grid, over, limit, under_c, over_c))
            covered.update(flat[q][0] for q in done)
    return pieces, frozenset(covered)


def _run(
    flat: list[tuple[Cell, Move]],
    run: list[int],
    colour_id: str,
    grid: TravelGrid,
    over,
    limit: int,
    under_c: tuple[Corner, Corner],
    over_c: tuple[Corner, Corner],
) -> BlockPorts:
    cells = [flat[q][0] for q in run]
    before = flat[run[0] - 1][1] if run[0] > 0 else None
    after = flat[run[-1]][1]
    entries = [before.entry if before is not None and not before.brk else under_c[0]]
    entries += [flat[q - 1][1].entry for q in run[1:]]
    exits = [flat[q][1].exit for q in run[:-1]] + [after.exit if not after.brk else over_c[0]]
    paths = [flat[q][1].path for q in run[:-1]]
    keep_entry = before is not None and not before.brk
    return run_block(cells, entries, exits, paths, colour_id, grid, over, limit, keep_entry, not after.brk)


__all__ = ["MAX_EXTRA_ROUNDS", "MAX_IMPROVED", "MAX_PIVOTS", "MAX_REROUTED", "Move", "StencilChain", "StencilChains", "solve_stencils", "stencil_pieces"]
