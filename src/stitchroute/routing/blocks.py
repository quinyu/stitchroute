"""Blocks of one colour, their ports, block sequencing and thread splitting.

Blocks (full crosses never share a block with ornaments):

* ``solid``: a 4-connected component of two or more full-cross cells.
* ``chain``: a maximal straight run of two or more singleton cells (cells
  with no 4-neighbour of their colour) whose consecutive cells are two apart
  in the Manhattan metric: down-right ``(1, 1)``, down-left ``(-1, 1)``, or
  with a one-cell gap across ``(2, 0)`` or down ``(0, 2)`` (Lemma 2). Longer
  runs are taken first, then by (y, x) of their first cell, then in that
  direction order. No general ordering of scattered cells is attempted: that
  is a Hamiltonian-path problem.
* ``single``: any other singleton cell.
* ``ornament``: one ornament segment.

Each block exposes *entries* (the hole its first segment starts at) and, for
each entry, the holes it can then end at:

* solid and single: the canonical root (first cell in row-major order),
  entered at either under corner and left at either over corner, all four
  pairs perfect by Lemma 3;
* chain: worked from either end, entered at the lemma's corner or the first
  cell's other under corner, left at the lemma's corner or the last cell's
  other over corner;
* ornament: either end, then the other end.

A unit backside move from one block to the next is possible only when the
next block's root has the same parity as the previous block's last cell (the
paper's parity argument); otherwise the connection uses weighted travel or a
thread break.

Sequencing works on ports, never on a block's inside:

1. Nearest neighbour: from the current block's possible exits, the next block
   and entry are the cheapest by weighted travel; the travel cost counts as
   ``thread_break_cost`` when a thread break replaces it. Ties: no break
   first, then entry hole ``(y, x)``, port index, block key. Ornaments are
   sequenced with the full-cross blocks of their colour (amendment 5; see
   :mod:`.ornaments`).
2. 2-opt on the block order with every block's ports fixed: reverse a run of
   blocks when that strictly lowers the total connection cost; deterministic
   scan order.
3. Threads: consecutive blocks are joined by the cheapest travel; a new thread
   starts when that costs strictly more than ``thread_break_cost``, is longer
   than ``max_travel_length``, or would have zero length.
"""

from __future__ import annotations

import heapq
import itertools
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum

from stitchroute.core.geometry import Corner, Diagonal, Hole, HolePair
from stitchroute.core.model import Ornament, Project, Segment, SegmentKind, SegmentRole
from stitchroute.core.route import BacksideMove, CostBreakdown, Diagnostic, Severity, Thread

from . import perfect
from .segments import ornament_segment
from .travel import TravelGrid, TravelSearch

Cell = tuple[int, int]

#: Limit on 2-opt passes over the block order (each pass must improve the cost).
MAX_TWO_OPT_PASSES = 100


class BlockKind(Enum):
    SOLID = "solid"
    CHAIN = "chain"
    SINGLE = "single"
    ORNAMENT = "ornament"
    #: A run of a periodic lane through an open repeat's copies, routed in advance (:mod:`.periodic`).
    LANE = "lane"


_KIND_ORDER = {kind: i for i, kind in enumerate(BlockKind)}


@dataclass(frozen=True, slots=True)
class Block:
    """A unit of routing: its inside is stitched in one go, between an entry and an exit."""

    id: str
    kind: BlockKind
    colour_id: str
    #: Solid: all cells in (y, x) order. Chain: top to bottom. Single: one cell.
    cells: tuple[Cell, ...] = ()
    ornament: Ornament | None = None

    @property
    def key(self) -> tuple[int, int, int, str]:
        """Canonical order: (y, x) of the first cell (or the ornament's first hole), kind, id."""
        if self.ornament is not None:
            return (self.ornament.p1.y, self.ornament.p1.x, _KIND_ORDER[self.kind], self.id)
        x, y = self.cells[0]
        return (y, x, _KIND_ORDER[self.kind], self.id)


def _row_major(cells) -> list[Cell]:
    return sorted(cells, key=lambda c: (c[1], c[0]))


def decompose(
    project: Project, colour_id: str, *, skip: frozenset[Cell] = frozenset()
) -> tuple[tuple[Block, ...], tuple[Block, ...]]:
    """The full-cross blocks and the ornament blocks of one colour, each in canonical order.

    Cells in ``skip`` (routed in advance, such as the lanes of an open repeat) are left out.
    """
    cells = {cell.position for cell in project.cells if cell.colour_id == colour_id} - skip
    blocks: list[Block] = []
    singletons: set[Cell] = set()
    seen: set[Cell] = set()
    for start in _row_major(cells):
        if start in seen:
            continue
        component = [start]
        seen.add(start)
        i = 0
        while i < len(component):
            x, y = component[i]
            for n in ((x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1)):
                if n in cells and n not in seen:
                    seen.add(n)
                    component.append(n)
            i += 1
        if len(component) == 1:
            singletons.add(start)
        else:
            ordered = tuple(_row_major(component))
            blocks.append(Block(f"solid-{ordered[0][0]}-{ordered[0][1]}", BlockKind.SOLID, colour_id, ordered))

    for chain in _chains(singletons):
        step = (chain[1][0] - chain[0][0], chain[1][1] - chain[0][1])
        name = _CHAIN_NAMES[step]
        blocks.append(Block(f"chain-{name}-{chain[0][0]}-{chain[0][1]}", BlockKind.CHAIN, colour_id, chain))
        singletons.difference_update(chain)
    for cell in _row_major(singletons):
        blocks.append(Block(f"single-{cell[0]}-{cell[1]}", BlockKind.SINGLE, colour_id, (cell,)))

    ornaments = [
        Block(f"ornament-{o.id}", BlockKind.ORNAMENT, colour_id, (), o)
        for o in project.ornaments
        if o.colour_id == colour_id
    ]
    return tuple(sorted(blocks, key=lambda b: b.key)), tuple(sorted(ornaments, key=lambda b: b.key))


_CHAIN_NAMES = {(1, 1): "dr", (-1, 1): "dl", (2, 0): "h", (0, 2): "v"}


def _chains(singletons: set[Cell]) -> list[tuple[Cell, ...]]:
    """Maximal straight Lemma 2 runs of two or more singletons, longest first."""
    heap: list[tuple[int, int, int, int, tuple[Cell, ...]]] = []
    for d, (dx, dy) in enumerate(perfect.CHAIN_STEPS):
        for x, y in _row_major(singletons):
            if (x - dx, y - dy) in singletons:
                continue  # not the first cell of a run
            run = [(x, y)]
            while (run[-1][0] + dx, run[-1][1] + dy) in singletons:
                run.append((run[-1][0] + dx, run[-1][1] + dy))
            if len(run) >= 2:
                heapq.heappush(heap, (-len(run), y, x, d, tuple(run)))
    taken: set[Cell] = set()
    chains: list[tuple[Cell, ...]] = []
    while heap:
        _, _, _, d, run = heapq.heappop(heap)
        if not taken.intersection(run):
            chains.append(run)
            taken.update(run)
            continue
        piece: list[Cell] = []
        for cell in run + (None,):  # type: ignore[operator]
            if cell is not None and cell not in taken:
                piece.append(cell)
                continue
            if len(piece) >= 2:
                heapq.heappush(heap, (-len(piece), piece[0][1], piece[0][0], d, tuple(piece)))
            piece = []
    return chains


# -- ports --------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Entry:
    """Where a block can be entered, and where it can then be left."""

    hole: Hole
    #: Port index of ``hole`` in the cell of the first segment (ornaments: in the
    #: cell at the ornament's top-left hole).
    port: int
    #: Block-specific detail of how the block is worked from here.
    variant: tuple
    #: Holes the block can end at after this entry, in canonical order.
    exits: tuple[Hole, ...]
    #: The exit used when nothing follows.
    default_exit: Hole

    @property
    def key(self) -> tuple:
        return (self.hole.y, self.hole.x, self.port, self.variant)


@dataclass(slots=True)
class BlockPorts:
    block: Block
    over: Diagonal
    entries: tuple[Entry, ...]  # canonical order
    #: For each possible exit, the first entry (canonical order) it can follow.
    entry_for_exit: dict[Hole, Entry]
    #: The entry used when the thread starts here and nothing decides otherwise:
    #: the first entry, or for a chain the first entry the port-parity lemma uses.
    preferred: Entry | None = None
    #: A route fixed in advance (a symmetry copy or its representative): the
    #: block has exactly this one entry and exit, and is worked exactly so.
    fixed_items: tuple[Segment | BacksideMove, ...] | None = None
    #: A lane run routed in advance (:mod:`.periodic`): how it is worked for each entry hole and exit hole.
    worked: Mapping[tuple[Hole, Hole], tuple[Segment | BacksideMove, ...]] | None = None

    @property
    def first_entry(self) -> Entry:
        return self.preferred or self.entries[0]

    @property
    def all_exits(self) -> tuple[Hole, ...]:
        return tuple(sorted(self.entry_for_exit))


def block_ports(block: Block, over: Diagonal) -> BlockPorts:
    if block.kind is BlockKind.ORNAMENT:
        return _ornament_ports(block, over)
    if block.kind is BlockKind.CHAIN:
        return _chain_ports(block, over)
    return _region_ports(block, over)


def fixed_ports(block: Block, over: Diagonal, items: Sequence[Segment | BacksideMove]) -> BlockPorts:
    """Ports allowing only the given route: its first hole in, its last hole out."""
    first, last = items[0], items[-1]
    assert isinstance(first, Segment) and isinstance(last, Segment) and first.cell is not None
    port = (first.p1.x - first.cell[0]) + 2 * (first.p1.y - first.cell[1])
    entry = Entry(first.p1, port, (-1,), (last.p2,), last.p2)
    return BlockPorts(block, over, (entry,), {last.p2: entry}, fixed_items=tuple(items))


def _region_ports(block: Block, over: Diagonal) -> BlockPorts:
    root = block.cells[0]
    exits = tuple(sorted(c.hole(*root) for c in perfect.over_corners(over)))
    default = perfect.over_corners(over)[0].hole(*root)
    entries = tuple(
        Entry(corner.hole(*root), corner.value, (corner.value,), exits, default)
        for corner in perfect.under_corners(over)
    )
    entries = tuple(sorted(entries, key=lambda e: e.key))
    return BlockPorts(block, over, entries, {hole: entries[0] for hole in exits})


def _chain_traversals(block: Block) -> tuple[tuple[Cell, ...], tuple[Cell, ...]]:
    return block.cells, tuple(reversed(block.cells))


def _chain_ports(block: Block, over: Diagonal) -> BlockPorts:
    entries: list[Entry] = []
    for t, cells in enumerate(_chain_traversals(block)):
        lemma = perfect.chain_stitches(cells, over)
        alt_exit = perfect.chain_stitches(cells, over, alt_last=True)[-1].end_hole
        lemma_exit = lemma[-1].end_hole
        exits = tuple(sorted((lemma_exit, alt_exit)))
        for alt in (False, True):
            first = perfect.chain_stitches(cells, over, alt_first=alt)[0]
            entries.append(Entry(first.start_hole, first.start.value, (t, int(alt)), exits, lemma_exit))
    entries.sort(key=lambda e: e.key)
    entry_for_exit: dict[Hole, Entry] = {}
    for entry in sorted(entries, key=lambda e: (e.variant[1], e.key)):  # lemma entries first
        for hole in entry.exits:
            entry_for_exit.setdefault(hole, entry)
    preferred = next(e for e in entries if not e.variant[1])
    return BlockPorts(block, over, tuple(entries), entry_for_exit, preferred=preferred)


def _ornament_ports(block: Block, over: Diagonal) -> BlockPorts:
    o = block.ornament
    assert o is not None
    x0, y0 = min(o.p1.x, o.p2.x), min(o.p1.y, o.p2.y)

    def port(h: Hole) -> int:
        return (h.x - x0) + 2 * (h.y - y0)

    entries = sorted(
        (
            Entry(o.p1, port(o.p1), (0,), (o.p2,), o.p2),
            Entry(o.p2, port(o.p2), (1,), (o.p1,), o.p1),
        ),
        key=lambda e: e.key,
    )
    entry_for_exit = {e.default_exit: e for e in entries}
    return BlockPorts(block, over, tuple(entries), entry_for_exit)


def block_items(
    ports: BlockPorts, entry: Entry, exit_: Hole, grid: TravelGrid
) -> tuple[list[Segment | BacksideMove], list[Diagnostic]]:
    """The block worked from ``entry`` to ``exit_``: segments joined by backside moves."""
    block, over = ports.block, ports.over
    if exit_ not in entry.exits:
        raise ValueError(f"block {block.id} cannot end at {exit_} after entering at {entry.hole}")
    if ports.fixed_items is not None:
        return list(ports.fixed_items), []
    if ports.worked is not None:
        return list(ports.worked[(entry.hole, exit_)]), []
    if block.kind is BlockKind.ORNAMENT:
        assert block.ornament is not None
        segment = ornament_segment(block.ornament)
        return [segment if segment.p1 == entry.hole else segment.reversed()], []
    if block.kind is BlockKind.CHAIN:
        t, alt_first = entry.variant
        cells = _chain_traversals(block)[t]
        stitches = perfect.chain_stitches(cells, over, alt_first=bool(alt_first), alt_last=exit_ != entry.default_exit)
        return perfect.stitch_items(stitches, block.colour_id, over, grid, f"block {block.id}", strict=False)
    root = block.cells[0]
    exit_corner = next(c for c in perfect.over_corners(over) if c.hole(*root) == exit_)
    stitches = perfect.route_region(block.cells, root, Corner(entry.port), exit_corner, over)
    return perfect.stitch_items(stitches, block.colour_id, over, grid, f"block {block.id}", strict=True)


# -- precedence ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Precedence:
    """Outline ornaments that wait for a full cross they border (amendment 6).

    ``support`` maps an ornament's hole pair to the cells of this colour's
    full crosses beside its edge: one of them must be complete (its over
    diagonal worked) before the ornament. ``block_of`` maps those cells to
    their blocks.
    """

    support: Mapping[HolePair, frozenset[Cell]] = field(default_factory=dict)
    block_of: Mapping[Cell, str] = field(default_factory=dict)

    def blocks(self, cells: frozenset[Cell]) -> frozenset[str]:
        return frozenset(self.block_of[c] for c in cells)

    def needs(self, ports: BlockPorts) -> tuple[frozenset[str], ...]:
        """Sets of block ids: before this block, each set must have one of its blocks.

        An ornament block needs a block holding a cross it borders. A
        full-cross block with an ornament worked inside it needs the same,
        unless a cross the ornament borders is completed earlier in the block.
        """
        if not self.support:
            return ()
        block = ports.block
        if block.ornament is not None:
            cells = self.support.get(block.ornament.holes)
            return (self.blocks(cells),) if cells else ()
        if ports.fixed_items is None:
            return ()
        needs = []
        complete: set[Cell] = set()
        for item in ports.fixed_items:
            if not isinstance(item, Segment):
                continue
            if item.kind is SegmentKind.ORNAMENT:
                cells = self.support.get(HolePair(item.p1, item.p2))
                if cells and not cells & complete:
                    needs.append(self.blocks(cells) - {block.id})
            elif item.role is SegmentRole.OVER and item.cell is not None:
                complete.add(item.cell)
        return tuple(needs)

    def holds(self, order: Sequence[BlockPorts]) -> bool:
        """Whether every block in ``order`` comes after what it needs."""
        placed: set[str] = set()
        for ports in order:
            if any(not need & placed for need in self.needs(ports)):
                return False
            placed.add(ports.block.id)
        return True


NO_PRECEDENCE = Precedence()


# -- sequencing ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Placement:
    """A block in the working order, with its ports fixed."""

    ports: BlockPorts
    entry: Entry
    exit: Hole

    @property
    def block(self) -> Block:
        return self.ports.block


def _connection(search: TravelSearch, target: Hole, grid: TravelGrid) -> tuple[int, bool, int | None]:
    """(effective cost, thread break?, travel length) of reaching ``target`` in ``search``."""
    settings = grid.settings
    cost = search.cost(target)
    if cost is None:
        return settings.thread_break_cost, True, None
    length = search.length(target)
    assert length is not None
    if settings.breaks_thread(cost, length):
        return settings.thread_break_cost, True, length
    return cost, False, length


def _entry_index(holes: Iterable[Hole]) -> dict[tuple[int, int], list[int]]:
    """The indices of ``holes`` by ``(x, y)``."""
    index: dict[tuple[int, int], list[int]] = {}
    for j, hole in enumerate(holes):
        index.setdefault((hole.x, hole.y), []).append(j)
    return index


def _connection_row(
    search: TravelSearch, entries: dict[tuple[int, int], list[int]], size: int, grid: TravelGrid, zeros: tuple[int, ...]
) -> list[int]:
    """The effective cost of each connection from ``search`` to ``size`` entries (``entries`` as :func:`_entry_index`
    gives), as :func:`_connection` prices it, and 0 at the indices in ``zeros``.

    Only the holes the search reached are looked at: an entry beyond its reach is a thread break.
    """
    row = [grid.settings.thread_break_cost] * size
    for key in search.reached_keys():
        found = entries.get(key)
        if found:
            value = _connection(search, Hole(*key), grid)[0]
            for j in found:
                row[j] = value
    for j in zeros:
        row[j] = 0
    return row


def sequence(
    ports: Sequence[BlockPorts],
    grid: TravelGrid,
    *,
    anchor: Hole | None = None,
    start: str | None = None,
    precedence: Precedence = NO_PRECEDENCE,
) -> list[Placement]:
    """Nearest-neighbour order of the blocks, starting after ``anchor``.

    Without an anchor the order starts at block ``start`` (an id), or at the
    first block in canonical order. A block is a candidate only once what it
    needs (``precedence``) is placed.
    """
    if not ports:
        return []
    limit = grid.settings.thread_break_cost
    remaining = {p.block.id: p for p in sorted(ports, key=lambda p: p.block.key)}
    needs = {p.block.id: precedence.needs(p) for p in remaining.values()}
    placed: set[str] = set()
    index: dict[Hole, list[tuple[BlockPorts, Entry]]] = {}
    for p in remaining.values():
        for entry in p.entries:
            index.setdefault(entry.hole, []).append((p, entry))

    def ready(block_id: str) -> bool:
        return all(need & placed for need in needs[block_id])

    # The blocks a thread break may go to, best first; those placed are skipped, and dropped from the front.
    by_entry = sorted(remaining.values(), key=lambda q: (q.first_entry.key, q.block.key))
    front = 0

    def break_candidate() -> tuple[tuple, BlockPorts, Entry]:
        nonlocal front
        while by_entry[front].block.id not in remaining:
            front += 1
        p = next(q for q in itertools.islice(by_entry, front, None) if q.block.id in remaining and ready(q.block.id))
        e = p.first_entry
        return ((limit, True, *e.key[:3], p.block.key, e.variant), p, e)

    placements: list[Placement] = []
    current: BlockPorts | None = None
    current_entry: Entry | None = None
    if anchor is None:
        first = start if start is not None else next(b for b in remaining if ready(b))
        current = remaining.pop(first)
        placed.add(first)
        sources: tuple[Hole, ...] = current.all_exits
    else:
        sources = (anchor,)

    while True:
        if not remaining:
            if current is not None:
                entry = current_entry or current.first_entry
                placements.append(Placement(current, entry, entry.default_exit))
            return placements
        search = grid.search(sources, limit)
        best = break_candidate()
        for hole in search.reached():
            for p, entry in index.get(hole, ()):
                if p.block.id not in remaining or not ready(p.block.id):
                    continue
                eff, brk, _ = _connection(search, hole, grid)
                key = (eff, brk, *entry.key[:3], p.block.key, entry.variant)
                if key < best[0]:
                    best = (key, p, entry)
        key, chosen, chosen_entry = best
        brk = key[1]
        if current is not None:
            if brk:
                entry = current_entry or current.first_entry
                exit_ = entry.default_exit
            else:
                exit_ = search.source(chosen_entry.hole)
                assert exit_ is not None
                entry = current_entry or current.entry_for_exit[exit_]
            placements.append(Placement(current, entry, exit_))
        current = remaining.pop(chosen.block.id)
        placed.add(chosen.block.id)
        current_entry = None if brk else chosen_entry
        sources = current_entry.exits if current_entry is not None else current.all_exits


def connection_cost(placements: Sequence[Placement], grid: TravelGrid) -> int:
    """The total effective cost of joining consecutive blocks (a thread break counts ``thread_break_cost``)."""
    limit = grid.settings.thread_break_cost
    return sum(
        _connection(grid.search((p.exit,), limit), q.entry.hole, grid)[0] for p, q in zip(placements, placements[1:])
    )


def two_opt(
    placements: list[Placement],
    grid: TravelGrid,
    *,
    anchor: Hole | None = None,
    precedence: Precedence = NO_PRECEDENCE,
) -> list[Placement]:
    """Reverse runs of the block order while that strictly lowers the total connection cost.

    A reversal that would put a block before everything one of its needs
    names (``precedence``) is skipped.
    """
    k = len(placements)
    if k < 2:
        return list(placements)
    limit = grid.settings.thread_break_cost
    entries = _entry_index(q.entry.hole for q in placements)
    cost = [_connection_row(grid.search((p.exit,), limit), entries, k, grid, (i,)) for i, p in enumerate(placements)]
    start = [0] * k
    if anchor is not None:
        search = grid.search((anchor,), limit)
        start = [_connection(search, q.entry.hole, grid)[0] for q in placements]

    order = list(range(k))
    needs = [precedence.needs(p.ports) for p in placements]
    ids = [p.block.id for p in placements]
    constrained = any(needs)
    position = {b: m for m, b in enumerate(ids)}

    def reversal_keeps_precedence(i: int, j: int) -> bool:
        """After reversing ``order[i..j]``, the block now at ``m`` has before it ``order[:i]`` and ``order[m+1..j]``."""
        for m in range(i, j + 1):
            for need in needs[order[m]]:
                if not any(position[b] < i or m < position[b] <= j for b in need):
                    return False
        return True

    def prefix() -> tuple[list[int], list[int]]:
        forward, backward = [0], [0]
        for m in range(k - 1):
            forward.append(forward[-1] + cost[order[m]][order[m + 1]])
            backward.append(backward[-1] + cost[order[m + 1]][order[m]])
        return forward, backward

    forward, backward = prefix()
    for _ in range(MAX_TWO_OPT_PASSES):
        improved = False
        for i in range(k - 1):
            # What reversing order[i..j] changes, for each j: the links into position i and out of position j, and
            # the run between, worked backwards. order[i - 1] stays; order[i] changes with each reversal made.
            into = start if i == 0 else cost[order[i - 1]]
            first = order[i]
            before_in, forward_i, backward_i = into[first], forward[i], backward[i]
            for j in range(i + 1, k):
                last = order[j]
                if j < k - 1:
                    after = order[j + 1]
                    before_out, after_out = cost[last][after], cost[first][after]
                else:
                    before_out = after_out = 0
                delta = (
                    into[last] + (backward[j] - backward_i) + after_out
                    - before_in - (forward[j] - forward_i) - before_out
                )
                if delta < 0 and (not constrained or reversal_keeps_precedence(i, j)):
                    order[i : j + 1] = reversed(order[i : j + 1])
                    forward, backward = prefix()
                    if constrained:
                        position = {ids[n]: m for m, n in enumerate(order)}
                    improved = True
                    first = order[i]
                    before_in, forward_i, backward_i = into[first], forward[i], backward[i]
        if not improved:
            break
    return [placements[i] for i in order]


#: Limit on passes of :func:`or_opt` (each pass must lower the cost).
MAX_OR_OPT_PASSES = 20


def or_opt(
    placements: list[Placement], grid: TravelGrid, *, precedence: Precedence = NO_PRECEDENCE, longest: int = 3
) -> list[Placement]:
    """Move runs of up to ``longest`` blocks elsewhere in the order, each kept as it is worked, while that strictly
    lowers the total connection cost. A move that would put a block before everything one of its needs names
    (``precedence``) is skipped. Runs are tried shortest first, then in order; each run goes to its best place."""
    k = len(placements)
    if k < 3:
        return list(placements)
    limit = grid.settings.thread_break_cost
    # cost[a][b]: the connection cost from block a to block b; index k stands for no block (before the first or
    # after the last), and links to it cost nothing.
    entries = _entry_index(q.entry.hole for q in placements)
    cost = [
        _connection_row(grid.search((p.exit,), limit), entries, k + 1, grid, (i, k)) for i, p in enumerate(placements)
    ]
    cost.append([0] * (k + 1))
    constrained = any(precedence.needs(p.ports) for p in placements)

    order = list(range(k))
    for _ in range(MAX_OR_OPT_PASSES):
        improved = False
        for length in range(1, longest + 1):
            i = 0
            while i + length <= len(order):
                run = order[i : i + length]
                first, last = run[0], run[-1]
                before = order[i - 1] if i > 0 else k
                after = order[i + length] if i + length < k else k
                gain = cost[before][first] + cost[last][after] - cost[before][after]
                rest = order[:i] + order[i + length :]
                padded = [k, *rest, k]  # padded[j], padded[j + 1]: the blocks either side of place j in rest
                from_last = cost[last]
                best: tuple[int, int] | None = None
                for j in range(len(rest) + 1):
                    if j == i:
                        continue
                    p_, q_ = padded[j], padded[j + 1]
                    from_p = cost[p_]
                    delta = from_p[first] + from_last[q_] - from_p[q_] - gain
                    if delta < 0 and (best is None or delta < best[0]):
                        new = rest[:j] + run + rest[j:]
                        if not constrained or precedence.holds([placements[n].ports for n in new]):
                            best = (delta, j)
                if best is not None:
                    j = best[1]
                    order = rest[:j] + run + rest[j:]
                    improved = True
                i += 1
        if not improved:
            break
    return [placements[i] for i in order]


def order_threads(
    placements: Sequence[Placement], grid: TravelGrid, *, precedence: Precedence = NO_PRECEDENCE
) -> list[Placement]:
    """Put whole threads in nearest-neighbour order, keeping each thread's blocks, ports and direction.

    The threads are the runs of consecutive blocks that travel joins (a
    thread break splits them). The first thread stays first; after each, the
    next is the ready thread with the cheapest connection from its last
    block's exit to its first block's entry, then the nearest by squared
    straight-line distance, then the earlier one. A break counts
    ``thread_break_cost`` wherever it falls, so no new neighbour costs more
    than the break it replaces: the total connection cost never rises, and
    threads that come to lie next to each other may be joined by travel
    (amendment 8). Then :func:`_move_threads` moves threads left over to the
    end to where they fit (amendment 9).
    """
    if len(placements) < 3:
        return list(placements)
    limit = grid.settings.thread_break_cost
    runs: list[list[Placement]] = [[placements[0]]]
    for a, b in zip(placements, placements[1:]):
        if _connection(grid.search((a.exit,), limit), b.entry.hole, grid)[1]:
            runs.append([b])
        else:
            runs[-1].append(b)
    if len(runs) < 3:
        return list(placements)
    order = [runs[0]]
    rest = runs[1:]
    placed = {p.block.id for p in runs[0]}

    def ready(run: list[Placement]) -> bool:
        seen = set(placed)
        for p in run:
            if not all(need & seen for need in precedence.needs(p.ports)):
                return False
            seen.add(p.block.id)
        return True

    while rest:
        last = order[-1][-1]
        search = grid.search((last.exit,), limit)
        best: tuple[tuple, int] | None = None
        for k, run in enumerate(rest):
            if not ready(run):
                continue
            hole = run[0].entry.hole
            eff, brk, _ = _connection(search, hole, grid)
            key = (eff, brk, (hole.x - last.exit.x) ** 2 + (hole.y - last.exit.y) ** 2, k)
            if best is None or key < best[0]:
                best = (key, k)
        assert best is not None, "a thread's needs are always met by the threads before it"
        run = rest.pop(best[1])
        order.append(run)
        placed.update(p.block.id for p in run)
    return _move_threads(order, grid, precedence)


def _move_threads(runs: list[list[Placement]], grid: TravelGrid, precedence: Precedence) -> list[Placement]:
    """Move single threads to where they fit best, the first staying first (amendment 9).

    A thread is taken out from between its neighbours and put between two
    others, or last, when that strictly lowers the sum of the connection costs
    between threads (each capped at ``thread_break_cost``, as a break costs)
    or, at the same sum, the sum of the squared straight-line distances from
    each thread's last exit to the next thread's first entry; precedence must
    still hold. Each step makes the move that lowers them most (then the
    earlier thread, then the earlier place), until none does, after at most
    ``MAX_TWO_OPT_PASSES`` times the number of threads steps.
    """
    limit = grid.settings.thread_break_cost
    n = len(runs)
    # cost[a][b], dist[a][b]: the connection cost from thread a to thread b, and the squared distance from a's last
    # exit to b's first entry; column n stands for no thread after a, and costs nothing.
    entries = [run[0].entry.hole for run in runs]
    index = _entry_index(entries)
    cost = [
        _connection_row(grid.search((run[-1].exit,), limit), index, n + 1, grid, (a, n)) for a, run in enumerate(runs)
    ]
    dist = []
    for a, run in enumerate(runs):
        ex, ey = run[-1].exit.x, run[-1].exit.y
        row = [(ex - hole.x) ** 2 + (ey - hole.y) ** 2 for hole in entries]
        row[a] = 0
        row.append(0)
        dist.append(row)

    def holds(order: list[int]) -> bool:
        return precedence.holds([p.ports for k in order for p in runs[k]])

    order = list(range(n))
    for _ in range(MAX_TWO_OPT_PASSES * n):
        candidates = []
        for k in range(1, n):
            x, before, after = order[k], order[k - 1], order[k + 1] if k + 1 < n else n
            # The change in (cost, squared distance) of taking x out, then of putting it between a and b.
            cost_x, dist_x = cost[x], dist[x]
            taken0 = cost[before][after] - cost[before][x] - cost_x[after]
            taken1 = dist[before][after] - dist[before][x] - dist_x[after]
            rest = order[:k] + order[k + 1 :] + [n]
            for m in range(1, n):
                if m == k:
                    continue
                a, b = rest[m - 1], rest[m]
                cost_a = cost[a]
                change0 = taken0 + cost_a[x] + cost_x[b] - cost_a[b]
                if change0 > 0:
                    continue
                dist_a = dist[a]
                change1 = taken1 + dist_a[x] + dist_x[b] - dist_a[b]
                if change0 < 0 or change1 < 0:
                    candidates.append(((change0, change1), k, m))
        for _, k, m in sorted(candidates):
            rest = order[:k] + order[k + 1 :]
            candidate = rest[:m] + [order[k]] + rest[m:]
            if holds(candidate):
                order = candidate
                break
        else:
            break
    return [p for k in order for p in runs[k]]


# -- threads ------------------------------------------------------------------


@dataclass(slots=True)
class _OpenThread:
    items: list[Segment | BacksideMove]
    breakdown: CostBreakdown


def assemble(
    placements: Sequence[Placement],
    grid: TravelGrid,
    colour_id: str,
    *,
    first_thread: int = 0,
    fixed_blocks: frozenset[str] = frozenset(),
) -> tuple[list[Thread], list[Diagnostic]]:
    """Join placed blocks into threads, travelling on ``grid``.

    ``first_thread`` is the route index of the first thread, for diagnostics.
    ``fixed_blocks`` are the ids of blocks whose ports symmetry fixed: a seam
    between two full-cross blocks, one of them fixed, that is not one
    orthogonal step although their free ports would allow one is reported as
    a ``symmetry_seam_nonunit`` warning. Ornaments may lie between blocks:
    seams are only checked between two consecutive full-cross blocks.
    """
    from .symmetry import seam_diagnostic  # symmetry builds on this module

    threads: list[Thread] = []
    diagnostics: list[Diagnostic] = []
    open_thread: _OpenThread | None = None
    previous_exit: Hole | None = None
    previous_block: Block | None = None

    def close() -> None:
        if open_thread is not None:
            threads.append(Thread(colour_id, tuple(open_thread.items), open_thread.breakdown))

    for placement in placements:
        items, block_diagnostics = block_items(placement.ports, placement.entry, placement.exit, grid)
        diagnostics.extend(block_diagnostics)
        breakdown = sum((grid.breakdown(m.path) for m in items if isinstance(m, BacksideMove)), CostBreakdown())
        if open_thread is None:
            open_thread = _OpenThread(items, breakdown)
        else:
            assert previous_exit is not None
            target = placement.entry.hole
            reason = None
            path = None
            settings = grid.settings
            if previous_exit == target:
                reason = "the next stitch would start where the last one ended (zero-length travel)"
            else:
                path = grid.best_travel(previous_exit, target, settings.thread_break_cost)
                if path is None:
                    reason = f"the cheapest travel costs more than thread_break_cost ({settings.thread_break_cost})"
                elif settings.max_travel_length is not None and len(path) - 1 > settings.max_travel_length:
                    reason = f"the cheapest travel is longer than max_travel_length ({settings.max_travel_length})"
            assert previous_block is not None
            block = placement.block
            if (
                (previous_block.id in fixed_blocks or block.id in fixed_blocks)
                and BlockKind.ORNAMENT not in (previous_block.kind, block.kind)
            ):
                seam = seam_diagnostic(
                    previous_block, previous_exit, block, target, path if reason is None else None, placement.ports.over
                )
                if seam is not None:
                    diagnostics.append(seam)
            if reason is None:
                assert path is not None
                open_thread.items.append(grid.move(path))
                open_thread.items.extend(items)
                open_thread.breakdown = open_thread.breakdown + grid.breakdown(path) + breakdown
            else:
                close()
                diagnostics.append(
                    Diagnostic(
                        Severity.INFO,
                        "thread_break",
                        f"thread {first_thread + len(threads)} ({colour_id}) starts at {target}"
                        f" (block {placement.block.id}) instead of"
                        f" travelling from {previous_exit}: {reason}",
                    )
                )
                open_thread = _OpenThread(items, breakdown)
        previous_exit = placement.exit
        previous_block = placement.block
    close()
    return threads, diagnostics


__all__ = [
    "MAX_OR_OPT_PASSES",
    "MAX_TWO_OPT_PASSES",
    "NO_PRECEDENCE",
    "Block",
    "BlockKind",
    "BlockPorts",
    "Entry",
    "Placement",
    "Precedence",
    "assemble",
    "block_items",
    "block_ports",
    "connection_cost",
    "fixed_ports",
    "decompose",
    "or_opt",
    "order_threads",
    "sequence",
    "two_opt",
]
