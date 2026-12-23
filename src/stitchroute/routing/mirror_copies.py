"""Mirror copies: a block worked as the mirror image of another block's route, worked backwards (SPEC amendment 25).

Many patterns are mirror images of themselves left to right, or top to bottom, but for a few crosses: a pair of
animals whose hatching is a column out, a tree that leans. For each colour, the line its crosses are most often
mirrored across is found, upright and level (:func:`mirror_axes`); it is used only if at least
:data:`NEAR_MIRROR_SHARE` of the colour's crosses have their mirror image across it, in the same colour.

A block (:mod:`.blocks`) whose mirror image across that line is a whole block of the same colour is paired with it,
if symmetry has not fixed either block's route already (:mod:`.symmetry`). One block of each pair is worked as the
colour sequenced without symmetry would work it; its partner is worked as that route's mirror image, worked
backwards: a mirror lays the other diagonal on top, so its image is worked from the end, which lays the under
diagonal first again, as stencils and mirror lanes do (amendments 19 and 21). Every move of the copy is the image of a
move of the original, and must cost what it costs, or the pair is solved as usual. A block on the line, its own
image, and a block whose image is not a whole block (it differs by a cross or more) are solved as usual.

Three ways are offered for each line (:func:`mirror_plans`): every pair with the block before the line worked and the
one after it copied; every pair the other way round; and only the pairs the colour sequenced without symmetry already
enters and leaves where the copy would (so their ports are those it chose anyway). The engine sequences the colour
with each, and of those that cost no more than without them keeps the one that copies the most crosses, the
cheapest of those (:func:`.engine.route_project`).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from stitchroute.core.errors import RoutingError
from stitchroute.core.geometry import HolePair
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import Project, Segment, SegmentRole
from stitchroute.core.route import BacksideMove, CostBreakdown, Diagnostic, Route, Severity, Thread

from .blocks import Block, block_items, block_ports, decompose, fixed_ports
from .symmetry import ColourPlan, Isometry, PreferredPorts, mirror_h, mirror_v
from .travel import TravelGrid

Cell = tuple[int, int]

#: The least share of a colour's crosses, as (numerator, denominator), that must have their mirror image across a
#: line for its blocks to be copied across it.
NEAR_MIRROR_SHARE = (3, 4)

_SWAPPED = {SegmentRole.UNDER: SegmentRole.OVER, SegmentRole.OVER: SegmentRole.UNDER}


@dataclass(frozen=True, slots=True)
class MirrorAxis:
    """An upright (``level`` false: cell ``x -> total - x``) or level (cell ``y -> total - y``) line, and how many
    of a colour's ``crosses`` have their mirror image across it (``matched``, each of a pair counted)."""

    level: bool
    total: int
    matched: int
    crosses: int

    @property
    def isometry(self) -> Isometry:
        """The mirror on holes: a cell ``x -> total - x`` spans holes ``total - x`` to ``total + 1 - x``."""
        return mirror_h(self.total + 1) if self.level else mirror_v(self.total + 1)

    def cell(self, cell: Cell) -> Cell:
        x, y = cell
        return (x, self.total - y) if self.level else (self.total - x, y)

    def first_side(self, cell: Cell) -> bool:
        """Whether ``cell`` lies before the line: left of an upright line, above a level one."""
        along = cell[1] if self.level else cell[0]
        return 2 * along < self.total

    def describe(self) -> str:
        what, numbers = ("row", "rows") if self.level else ("column", "columns")
        letter = "y" if self.level else "x"
        if self.total % 2 == 0:
            line = f"about {what} {letter} = {self.total // 2}"
        else:
            line = f"about the line between {numbers} {letter} = {self.total // 2} and {self.total // 2 + 1}"
        return f"mirrored {'top to bottom' if self.level else 'left to right'} {line}"


def mirror_axes(cells: frozenset[Cell] | set[Cell]) -> list[MirrorAxis]:
    """The upright and the level line across which most of ``cells`` have their mirror image among ``cells``, each
    only if at least :data:`NEAR_MIRROR_SHARE` of them do (the nearer line to the start on a tie): upright first."""
    found: list[MirrorAxis] = []
    if len(cells) < 2:
        return found
    share, out_of = NEAR_MIRROR_SHARE
    for level in (False, True):
        lines: dict[int, int] = {}  # across -> the cells of the line as bits, one bit per position along
        for x, y in cells:
            along, across = (y, x) if level else (x, y)
            lines[across] = lines.get(across, 0) | (1 << along)
        width = max(bits.bit_length() for bits in lines.values())
        reversed_lines = [(bits, int(f"{bits:0{width}b}"[::-1], 2)) for bits in lines.values()]
        best: tuple[int, int] | None = None  # (matched, total)
        for total in range(2 * width - 1):
            shift = width - 1 - total  # bit a of the mirrored line is bit total - a of the line
            matched = 0
            for bits, mirrored in reversed_lines:
                moved = mirrored >> shift if shift >= 0 else mirrored << -shift
                matched += (bits & moved).bit_count()
            if best is None or matched > best[0]:
                best = (matched, total)
        assert best is not None
        matched, total = best
        if matched * out_of >= share * len(cells):
            found.append(MirrorAxis(level, total, matched, len(cells)))
    return found


def mirrored_backwards(
    items: Sequence[Segment | BacksideMove], iso: Isometry, grid: TravelGrid
) -> list[Segment | BacksideMove]:
    """A block route mapped through a mirror and worked from its end: the under and over diagonals change places
    under the mirror, and working backwards puts the under diagonal first again. Move costs are recomputed."""
    copied: list[Segment | BacksideMove] = []
    for item in reversed(items):
        if isinstance(item, Segment):
            p1, p2 = iso.hole(item.p2), iso.hole(item.p1)
            cell, orientation = HolePair(p1, p2).diagonal_cell()
            role = _SWAPPED.get(item.role, item.role)
            copied.append(dataclasses.replace(item, cell=cell, p1=p1, p2=p2, orientation=orientation, role=role))
        else:
            copied.append(grid.move(iso.hole(h) for h in reversed(item.path)))
    return copied


def _move_costs(items: Sequence[Segment | BacksideMove]) -> list[int]:
    return [item.cost for item in items if isinstance(item, BacksideMove)]


@dataclass(slots=True)
class MirrorPlan:
    """One way to copy a colour's blocks across a line: the plan symmetry made, with the pairs' ports fixed too."""

    axis: MirrorAxis
    #: Whether the blocks before the line are worked and those after it copied (or the other way round).
    first: bool
    #: Whether only the pairs whose ports the colour sequenced without symmetry already mirrors are copied.
    agreeing: bool
    plan: ColourPlan
    #: (worked block, copied block) for each pair.
    pairs: list[tuple[str, str]]
    #: Pairs left to be solved as usual because a copied move would cost differently.
    skipped: int
    #: How many crosses are worked as a mirror image.
    crosses: int


def mirror_plans(
    project: Project,
    colour_id: str,
    grid: TravelGrid,
    plan: ColourPlan,
    preferred: Callable[[], PreferredPorts],
) -> list[MirrorPlan]:
    """For each line :func:`mirror_axes` finds for the colour, three plans: every block before the line copied,
    mirrored and worked backwards, to its mirror image (where that is a whole block whose route symmetry has not
    fixed); every block after it; and only the pairs whose ports ``preferred`` already mirrors. ``preferred`` gives
    the entry and exit each worked block takes. Ways with no pair are left out."""
    cells = frozenset(c.position for c in project.cells if c.colour_id == colour_id)
    axes = mirror_axes(cells)
    if not axes:
        return []
    over = project.route_settings.over_diagonal
    blocks, _ = decompose(project, colour_id)
    by_cells = {frozenset(b.cells): b for b in blocks}
    free = [b for b in blocks if b.id not in plan.ports]
    found: list[MirrorPlan] = []
    chosen: PreferredPorts | None = None
    for axis in axes:
        partners: list[tuple[Block, Block]] = []
        for block in free:
            image = by_cells.get(frozenset(axis.cell(c) for c in block.cells))
            if image is not None and image.id != block.id and image.id not in plan.ports:
                partners.append((block, image))
        if not partners:
            continue
        if chosen is None:
            chosen = preferred()
        iso = axis.isometry
        for first, agreeing in ((True, False), (False, False), (True, True)):
            ports = dict(plan.ports)
            pairs: list[tuple[str, str]] = []
            pending: list[tuple[Block, Block, list]] = []
            skipped = 0
            for block, image in partners:
                if axis.first_side(block.cells[0]) != first:
                    continue
                own = block_ports(block, over)
                entry, exit_ = own.first_entry, own.first_entry.default_exit
                if block.id in chosen:
                    want_entry, want_exit = chosen[block.id]
                    if want_entry in own.entries and want_exit in want_entry.exits:
                        entry, exit_ = want_entry, want_exit
                items, problems = block_items(own, entry, exit_, grid)
                if problems:
                    continue  # a chain that needed weighted travel: no exact route to copy
                copy = mirrored_backwards(items, iso, grid)
                if agreeing:
                    own_way = chosen.get(image.id)
                    if own_way is None or (own_way[0].hole, own_way[1]) != (copy[0].p1, copy[-1].p2):
                        continue
                laid = [item.cell for item in copy if isinstance(item, Segment)]
                if sorted(set(laid)) != sorted(image.cells) or len(laid) != 2 * len(image.cells):
                    raise RoutingError(
                        "symmetry_copy_invalid",
                        f"mirroring block {block.id} to block {image.id}: the copied segments do not cover the block's"
                        " cells, two diagonals each",
                    )
                if _move_costs(copy) != _move_costs(items)[::-1]:
                    skipped += 1
                    continue
                ports[block.id] = fixed_ports(block, over, items)
                ports[image.id] = fixed_ports(image, over, copy)
                pairs.append((block.id, image.id))
                pending.append((block, image, copy))
            if not pairs:
                continue
            _validate(project, colour_id, pending, grid)
            copied = [image for _, image in pairs]
            in_pairs = {b for pair in pairs for b in pair}
            note = _note(colour_id, axis, pairs, skipped)
            diagnostics = [
                d for d in plan.diagnostics if not (d.code == "symmetry_resolved" and _names_block(d, in_pairs))
            ]
            variant = ColourPlan(
                ports,
                diagnostics + [note],
                list(plan.copied) + copied,
                [b for b in plan.re_solved if b not in in_pairs],
            )
            crosses = sum(len(image.cells) for _, image, _ in pending)
            found.append(MirrorPlan(axis, first, agreeing, variant, pairs, skipped, crosses))
    return found


def _names_block(diagnostic: Diagnostic, blocks: set[str]) -> bool:
    """Whether a ``symmetry_resolved`` note is about one of ``blocks`` (it starts ``block <id> (``)."""
    words = diagnostic.message.split(" ", 2)
    return len(words) > 1 and words[1] in blocks


def _note(colour_id: str, axis: MirrorAxis, pairs: list[tuple[str, str]], skipped: int) -> Diagnostic:
    share = "every cross" if axis.matched == axis.crosses else f"{axis.matched} of {axis.crosses} crosses"
    listed = ", ".join(f"{image} from {block}" for block, image in pairs)
    message = (
        f"{colour_id}: {axis.describe()} ({share}): {len(pairs)} block(s) worked as the mirror image of another,"
        f" worked backwards: {listed}"
    )
    if skipped:
        message += (
            f"; {skipped} pair(s) solved as usual, because the stitches around them make the mirrored moves cost"
            " differently"
        )
    return Diagnostic(Severity.INFO, "symmetry_mirror_copied", message)


def _validate(project: Project, colour_id: str, pending: list[tuple[Block, Block, list]], grid: TravelGrid) -> None:
    """Every mirrored block route, checked against every route invariant (one thread each)."""
    threads = []
    for _, _, copy in pending:
        moves = [m for m in copy if isinstance(m, BacksideMove)]
        breakdown = sum((grid.breakdown(m.path) for m in moves), CostBreakdown())
        threads.append(Thread(colour_id, tuple(copy), breakdown))
    issues = validate_route(project, Route(tuple(threads)), require_complete=False)
    if issues:
        issue = issues[0]
        block, image, _ = pending[issue.thread_index or 0]
        raise RoutingError(
            "symmetry_copy_invalid",
            f"mirroring block {block.id} to block {image.id} gives an invalid route: {issue.message}",
        )


__all__ = ["NEAR_MIRROR_SHARE", "MirrorAxis", "MirrorPlan", "mirror_axes", "mirror_plans", "mirrored_backwards"]
