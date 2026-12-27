"""Route a project: every colour with the single-colour engine, in palette order.

For each colour in use, in palette order (``Project.colours``):

1. Split the colour into blocks (:mod:`.blocks`); ornaments are separate
   one-segment blocks and never part of a full-cross region.
2. Fix the ports of the blocks symmetry copies (:mod:`.symmetry`). Each
   copied orbit's representative is worked from its first entry, or from the
   entry and exit it gets when the colour is sequenced without symmetry; the
   colour is sequenced with both and the cheaper kept (amendment 8). Where
   most of the colour's crosses are mirror images across a line, blocks are
   also worked as their mirror image's route, worked backwards
   (:mod:`.mirror_copies`); the colour is sequenced with each such way too, and
   of those that cost no more, the one copying the most crosses is kept
   (amendment 25).
3. Sequence all its blocks, full crosses and ornaments together (nearest
   neighbour from its first full-cross block, then 2-opt), so ornaments are
   worked along the path (amendment 5).
4. Move each ornament to its cheapest place, between blocks or inside a
   full-cross block (:mod:`.ornaments`), and repeat 2-opt, until neither
   lowers the colour's cost. Then put whole threads in nearest-neighbour
   order (amendment 8).

An outline ornament (an orthogonal ornament on an edge of a full cross)
waits until a cross it borders is complete (amendment 6). A cross of an
earlier colour is complete already; if it borders only crosses of later
colours it cannot wait, and an ``ornament_before_cross`` warning says so.
5. Join its blocks into threads (strict thread-break rule).

All travel uses one occupancy layer, fixed before any routing starts: the
full crosses of every colour plus the diagonal ornaments of every colour
(orthogonal ornaments occupy no cell). So the order in which colours or
ornaments are routed cannot change a travel cost. Threads of different
colours are never joined by backside travel: each colour change ends a
thread and starts a new one, which costs ``colour_change_cost`` and nothing
else. Every colour order has the same number of colour changes, so palette
order is the canonical colour order (until a spatial cross-colour cost is
introduced). Within a colour, the single-colour thread order is kept.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from stitchroute.core.errors import RoutingError
from stitchroute.core.geometry import cells_beside_step
from stitchroute.core.model import OpenRepeatRouting, OrnamentKind, Project
from stitchroute.core.route import Diagnostic, Route, RouteSymmetry, Severity, Thread

from .blocks import (
    Block,
    BlockPorts,
    Placement,
    Precedence,
    assemble,
    block_ports,
    decompose,
    or_opt,
    order_threads,
    sequence,
    two_opt,
)
from .compile import compile_route
from .lane_order import lane_order
from .ornaments import colour_cost, place_ornaments
from .chains import chain_options
from .mirror import solve_mirror
from .mirror_copies import mirror_plans
from .periodic import BandLanes, PeriodicBand, lane_pieces, solve_band
from .stencils import StencilChains, solve_stencils, stencil_pieces
from .segments import colours_in_use
from .symmetry import ColourPlan, PreferredPorts, analyse_symmetry, plan_colour, repeat_diagnostics
from .travel import TravelGrid

#: Limit on rounds of ornament placement and 2-opt (each round must lower the cost).
MAX_IMPROVEMENT_ROUNDS = 10


def _improve(
    placements: list[Placement],
    grid: TravelGrid,
    frozen: frozenset[str],
    precedence: Precedence,
    moves: bool = False,
) -> list[Placement]:
    """2-opt, then ornament placement and 2-opt again while ornaments move; then whole threads in nearest order.

    With ``moves`` (a colour with lanes, whose long blocks nearest-neighbour order joins poorly), runs of blocks
    are also moved elsewhere in the order (:func:`~.blocks.or_opt`) after the first 2-opt.
    """
    placements = two_opt(placements, grid, precedence=precedence)
    if moves:
        longest = max(3, min(len(placements) // 2, MAX_MOVED_RUN))
        placements = or_opt(placements, grid, precedence=precedence, longest=longest)
        placements = two_opt(placements, grid, precedence=precedence)
    for _ in range(MAX_IMPROVEMENT_ROUNDS):
        placements, moved = place_ornaments(placements, grid, frozen=frozen, precedence=precedence)
        if not moved:
            break
        placements = two_opt(placements, grid, precedence=precedence)
    return order_threads(placements, grid, precedence=precedence)


def outline_precedence(
    project: Project, colour_id: str, cross_blocks: tuple[Block, ...], ornament_blocks: tuple[Block, ...]
) -> tuple[Precedence, list[Diagnostic]]:
    """Which ornaments of ``colour_id`` wait for a full cross they border, and which cannot.

    An orthogonal ornament borders the full crosses in the two cells beside
    its edge. If one of them is of a colour stitched earlier (palette order),
    it is already there. Otherwise the ornament waits for one of its own
    colour's; if all of them are of later colours, a warning is reported and
    the ornament does not wait.
    """
    block_of = {cell: block.id for block in cross_blocks for cell in block.cells}
    if not any(b.ornament is not None and b.ornament.kind is OrnamentKind.ORTHOGONAL for b in ornament_blocks):
        return Precedence({}, block_of), []  # no outline ornament: nothing waits
    used = colours_in_use(project)
    earlier = frozenset(used[: used.index(colour_id)])
    crosses = {cell.position: cell.colour_id for cell in project.cells}
    support = {}
    diagnostics: list[Diagnostic] = []
    for block in ornament_blocks:
        o = block.ornament
        assert o is not None
        if o.kind is not OrnamentKind.ORTHOGONAL:
            continue
        beside = [c for c in cells_beside_step(o.p1, o.p2) if c in crosses]
        if not beside or any(crosses[c] in earlier for c in beside):
            continue
        own = frozenset(c for c in beside if crosses[c] == colour_id)
        if own:
            support[o.holes] = own
            continue
        later = sorted({crosses[c] for c in beside}, key=used.index)
        diagnostics.append(
            Diagnostic(
                Severity.WARNING,
                "ornament_before_cross",
                f"ornament {o.id} ({colour_id}) borders only full crosses of colours stitched later"
                f" ({', '.join(later)}), so it is worked before them; put {colour_id} after"
                f" {' and '.join(later)} in the palette to stitch it last",
            )
        )
    return Precedence(support, block_of), diagnostics


def free_ports(project: Project, colour_id: str, grid: TravelGrid) -> PreferredPorts:
    """The entry and exit of each block when the colour is sequenced without symmetry (amendment 8)."""
    over = project.route_settings.over_diagonal
    cross_blocks, ornament_blocks = decompose(project, colour_id)
    precedence, _ = outline_precedence(project, colour_id, cross_blocks, ornament_blocks)
    ports = [block_ports(b, over) for b in (*cross_blocks, *ornament_blocks)]
    first = min(cross_blocks, key=lambda b: b.key).id if cross_blocks else None
    placements = _improve(sequence(ports, grid, start=first, precedence=precedence), grid, frozenset(), precedence)
    return {p.block.id: (p.entry, p.exit) for p in placements}


#: The longest run of blocks moved elsewhere in the order of a colour with lanes.
MAX_MOVED_RUN = 12

#: The most lanes of one colour the sequencing also starts from.
MAX_LANE_STARTS = 16

#: Lanes laid in advance: their blocks, and the cells they cover.
Lanes = tuple[tuple[BlockPorts, ...], frozenset[tuple[int, int]]]
NO_LANES: Lanes = ((), frozenset())


class LaneWay(NamedTuple):
    """One way to lay a colour's crosses along one open repeat's copies."""

    #: What kind of way it is, the same for every band: ``"stencils"``, ``"lanes"``, ``"mirror"`` (mirror lanes), or
    #: ``("chains", n)`` for the band's n-th unit chain (best first).
    kind: object
    pieces: tuple[BlockPorts, ...]
    cells: frozenset[tuple[int, int]]
    note: Diagnostic


def _sequence_colour(
    project: Project, colour_id: str, grid: TravelGrid, plan: ColourPlan | None, lanes: Lanes = NO_LANES
) -> tuple[list[Placement], frozenset[str], list[Diagnostic]]:
    """Steps 1 to 4 for one colour: its placed blocks, the ids of those with fixed ports, and warnings."""
    over = project.route_settings.over_diagonal
    lane_ports, covered = lanes
    cross_blocks, ornament_blocks = decompose(project, colour_id, skip=covered)
    if lane_ports:
        cross_blocks = tuple(sorted((*cross_blocks, *(p.block for p in lane_ports)), key=lambda b: b.key))
    fixed = plan.ports if plan is not None else {}
    frozen = frozenset(fixed)
    laid = {p.block.id: p for p in lane_ports}

    precedence, warnings = outline_precedence(project, colour_id, cross_blocks, ornament_blocks)

    ports = [laid.get(b.id) or fixed.get(b.id) or block_ports(b, over) for b in cross_blocks]
    ports += [block_ports(b, over) for b in ornament_blocks]
    first = min(cross_blocks, key=lambda b: b.key).id if cross_blocks else None
    moves = bool(laid)
    placements = _improve(sequence(ports, grid, start=first, precedence=precedence), grid, frozen, precedence, moves)
    if (fixed or laid) and len(cross_blocks) > 1:
        # Fixed ports make the direction of a repeat matter: also start from the last block, and from each lane
        # (in block order, up to MAX_LANE_STARTS of them).
        starts = [cross_blocks[-1].id] + sorted(laid)[:MAX_LANE_STARTS]
        best = colour_cost(placements, grid)
        candidates = [sequence(ports, grid, start=s, precedence=precedence) for s in dict.fromkeys(starts) if s != first]
        if laid:
            others = [p for p in ports if p.block.id not in laid]
            candidates.append(lane_order(list(laid.values()), others, grid, precedence=precedence))
        for other in candidates:
            other = _improve(other, grid, frozen, precedence, moves)
            cost = colour_cost(other, grid)
            if cost < best:
                placements, best = other, cost
    assert precedence.holds([p.ports for p in placements])
    return placements, frozen, warnings


def route_colour(
    project: Project,
    colour_id: str,
    grid: TravelGrid,
    *,
    first_thread: int = 0,
    plan: ColourPlan | None = None,
    alternative: ColourPlan | None = None,
    lanes: Lanes = NO_LANES,
    lane_ways: Sequence[Sequence[LaneWay]] = (),
) -> tuple[list[Thread], list[Diagnostic]]:
    """The threads of one colour, travelling on ``grid``.

    ``plan`` fixes the ports and routes of the blocks symmetry copies; without
    it every block is solved on its own. ``alternative`` copies the same
    blocks with other representative ports (amendment 8): the colour is
    sequenced with both, and the alternative is kept only if it is strictly
    cheaper. ``lanes`` are blocks laid in advance along an open repeat's
    copies (:mod:`.periodic`); the cells they cover are left out of the
    colour's other blocks. ``lane_ways`` are, for each open repeat's band,
    the ways to lay them, in place of ``lanes``: the colour is sequenced with
    combinations of them (see :func:`_lane_search`), and the cheapest is kept.
    """
    notes: Sequence[Diagnostic] = ()
    if lane_ways:
        (placements, frozen, warnings), notes = _lane_search(project, colour_id, grid, plan, lane_ways)
    else:
        placements, frozen, warnings = _sequence_colour(project, colour_id, grid, plan, lanes)
    if alternative is not None:
        assert plan is not None and frozenset(alternative.ports) == frozen
        other, _, _ = _sequence_colour(project, colour_id, grid, alternative)
        if colour_cost(other, grid) < colour_cost(placements, grid):
            placements = other
    threads, diagnostics = assemble(placements, grid, colour_id, first_thread=first_thread, fixed_blocks=frozen)
    return threads, list(notes) + (list(plan.diagnostics) if plan is not None else []) + warnings + diagnostics


def _route_planned(
    project: Project,
    colour_id: str,
    grid: TravelGrid,
    first_thread: int,
    plan: ColourPlan,
    alternative: ColourPlan | None,
    mirrored: Sequence[tuple[ColourPlan, int]],
) -> tuple[list[Thread], list[Diagnostic], ColourPlan]:
    """The threads of one colour with the plan symmetry made, its alternative (as :func:`route_colour`) and the ways
    to copy blocks across a mirror, each with the number of crosses it copies (amendment 25). Of the mirrored ways
    with which the colour costs no more than without them, the one that copies the most crosses is kept, the
    cheapest of those, the first of those. Also the plan kept."""
    placements, frozen, warnings = _sequence_colour(project, colour_id, grid, plan)
    if alternative is not None:
        assert frozenset(alternative.ports) == frozen
        other, _, _ = _sequence_colour(project, colour_id, grid, alternative)
        if colour_cost(other, grid) < colour_cost(placements, grid):
            placements = other
    base = colour_cost(placements, grid)
    chosen = plan
    best: tuple[int, int] | None = None  # (crosses copied, -cost) of the mirrored way kept
    for variant, crosses in mirrored:
        if best is not None and crosses < best[0]:
            continue  # it cannot be kept: the way kept copies more
        other, other_frozen, other_warnings = _sequence_colour(project, colour_id, grid, variant)
        cost = colour_cost(other, grid)
        if cost <= base and (best is None or (crosses, -cost) > best):
            placements, frozen, warnings, chosen, best = other, other_frozen, other_warnings, variant, (crosses, -cost)
    threads, diagnostics = assemble(placements, grid, colour_id, first_thread=first_thread, fixed_blocks=frozen)
    return threads, list(chosen.diagnostics) + warnings + diagnostics, chosen


#: The most combinations of ways to lay a colour's open repeats the engine routes the colour with.
MAX_LANE_CHOICES = 16


def colour_lanes(
    project: Project, colour_id: str, grid: TravelGrid, bands: tuple[PeriodicBand, ...]
) -> list[list[LaneWay]]:
    """For each open repeat's band that lays some of one colour's full crosses, the ways to lay them: as the route
    settings say, unit chains (amendment 18) with each unit length the band allows and each join (amendment 20),
    and for a flipped repeat stencil chains (amendment 19), or lanes out and back (amendment 17); and, but for
    stencil by stencil where stencils are found, mirror lanes where the colour is the same upside down and they
    cost less every period than each other way found (amendment 21). Empty if no band lays any of the colour's
    crosses."""
    way = project.route_settings.open_repeats
    by_unit = way is not OpenRepeatRouting.OUT_AND_BACK
    per_band: list[list[LaneWay]] = []
    for band in bands:
        ways: list[LaneWay] = []
        stencils = solve_stencils(band, colour_id) if by_unit else None
        cheapest: float | None = None  # the cheapest way's cost every band period
        if stencils is not None:
            cheapest = stencils.period_cost
            pieces, cells = stencil_pieces(band, stencils, project, grid)
            if pieces:
                ways.append(LaneWay("stencils", tuple(pieces), cells, _stencils_note(band, stencils, cells, pieces)))
        if not (ways and way is OpenRepeatRouting.STENCIL_BY_STENCIL):
            found = chain_options(band, colour_id) if by_unit else [solve_band(band, colour_id)]
            for n, lanes in enumerate(found):
                if lanes is None:
                    continue
                per = lanes.period_cost * band.period / lanes.period
                cheapest = per if cheapest is None else min(cheapest, per)
                pieces, cells = lane_pieces(band, lanes, project, grid)
                if pieces:
                    kind = ("chains", n) if by_unit else "lanes"
                    ways.append(LaneWay(kind, tuple(pieces), cells, _lanes_note(band, lanes, cells, pieces)))
            mirrored = solve_mirror(band, colour_id)
            if mirrored is not None and (
                cheapest is None or mirrored.period_cost * band.period / mirrored.period < cheapest
            ):
                pieces, cells = lane_pieces(band, mirrored, project, grid)
                if pieces:
                    ways.append(LaneWay("mirror", tuple(pieces), cells, _lanes_note(band, mirrored, cells, pieces)))
        if ways:
            per_band.append(ways)
    return per_band


def _lane_search(
    project: Project,
    colour_id: str,
    grid: TravelGrid,
    plan: ColourPlan | None,
    lane_ways: Sequence[Sequence[LaneWay]],
) -> tuple[tuple[list[Placement], frozenset[str], list[Diagnostic]], list[Diagnostic]]:
    """The colour sequenced with the cheapest combination found of one way for each band, and that combination's
    notes (amendment 20).

    The combinations that lay every band the same kind of way come first (stencils on every band, every band's
    best unit chain, its next, and so on; a band without that kind takes its first way), in that order. From the
    cheapest of them, one band at a time takes each of its other ways, while that lowers the cost. The colour is
    sequenced with at most ``MAX_LANE_CHOICES`` combinations; one is kept only if it is strictly cheaper than
    those before it.
    """
    found: dict[tuple[int, ...], tuple[int, tuple[list[Placement], frozenset[str], list[Diagnostic]]]] = {}

    def cost_of(combination: tuple[int, ...]) -> int | None:
        """The colour's cost with this combination, sequencing it the first time; ``None`` past the limit."""
        if combination not in found:
            if len(found) >= MAX_LANE_CHOICES:
                return None
            chosen = [lane_ways[b][w] for b, w in enumerate(combination)]
            lanes = (tuple(p for way in chosen for p in way.pieces), frozenset(c for way in chosen for c in way.cells))
            sequenced = _sequence_colour(project, colour_id, grid, plan, lanes)
            found[combination] = (colour_cost(sequenced[0], grid), sequenced)
        return found[combination][0]

    kinds = list(dict.fromkeys(way.kind for ways in lane_ways for way in ways))
    starts = [
        tuple(next((w for w, way in enumerate(ways) if way.kind == kind), 0) for ways in lane_ways) for kind in kinds
    ]
    best: tuple[int, ...] | None = None
    best_cost = 0
    for combination in dict.fromkeys(starts):
        cost = cost_of(combination)
        if cost is not None and (best is None or cost < best_cost):
            best, best_cost = combination, cost
    assert best is not None
    improved = True
    while improved:
        improved = False
        for b, ways in enumerate(lane_ways):
            for w in range(len(ways)):
                combination = best[:b] + (w,) + best[b + 1 :]
                cost = cost_of(combination)
                if cost is not None and cost < best_cost:
                    best, best_cost, improved = combination, cost, True
    return found[best][1], [lane_ways[b][w].note for b, w in enumerate(best)]


def _lanes_note(band: PeriodicBand, lanes: BandLanes, cells: frozenset[tuple[int, int]], pieces: list) -> Diagnostic:
    laid = f"{len(cells)} crosses laid in {len(pieces)} run(s)"
    cost = (
        f"cost {lanes.period_cost} every {lanes.period} cell(s) ({lanes.crosses} full crosses, at best"
        f" {2 * lanes.crosses})"
    )
    if lanes.mirrored:
        message = (
            f"{lanes.colour_id}: {lanes.lanes} mirror lane(s) {band.axis.value} the open repeat's copies, half of them"
            f" the image of the other half ({lanes.mirrored} across the band's middle), {cost}; {laid}"
        )
        return Diagnostic(Severity.INFO, "open_repeat_mirror_lanes", message)
    if not lanes.chained:
        message = f"{lanes.colour_id}: {lanes.lanes} lane(s) {band.axis.value} the open repeat's copies, {cost}; {laid}"
        return Diagnostic(Severity.INFO, "open_repeat_lanes", message)
    joins = len(lanes.cycles)
    message = (
        f"{lanes.colour_id}: {joins} unit chain(s) {band.axis.value} the open repeat's copies, a unit every"
        f" {lanes.period} cell(s), {cost}; {joins - lanes.joins_doubled} of {joins} join(s) on no other back step,"
        f" back steps doubled in a unit {lanes.doubled}; {laid}"
    )
    return Diagnostic(Severity.INFO, "open_repeat_chains", message)


def _stencils_note(
    band: PeriodicBand, solved: StencilChains, cells: frozenset[tuple[int, int]], pieces: list
) -> Diagnostic:
    turns = solved.turns
    message = (
        f"{solved.colour_id}: {len(solved.chains)} stencil chain(s) {band.axis.value} the open repeat's copies, each"
        f" stencil from one mirror line to the next and the next one the same mirrored and worked backwards, cost"
        f" {solved.period_cost} every {solved.period} cell(s) ({solved.crosses} full crosses, at best"
        f" {2 * solved.crosses}); {solved.pivot_turns} of {turns} turn(s) on a cross on the mirror line,"
        f" {turns - solved.turns_doubled} of {turns} on no other back step, back steps doubled {solved.doubled};"
        f" {len(cells)} crosses laid in {len(pieces)} run(s)"
    )
    return Diagnostic(Severity.INFO, "open_repeat_stencils", message)


def route_project(project: Project, *, bands: tuple[PeriodicBand, ...] = ()) -> Route:
    """A complete route: the colours in palette order, each colour's threads in the order it was routed.

    ``bands`` are the open repeats' copies in ``project`` (amendment 17, :mod:`stitchroute.stretch`): their full
    crosses are laid unit by unit (amendment 18) or in lanes out and back, as ``route_settings.open_repeats``
    says, and symmetry is not used for a colour laid so.

    A pattern with regions (amendment 28) is routed region by region, each as a pattern of its own
    (:mod:`.regions`).
    """
    if project.regions:
        from .regions import route_by_regions  # which routes each region with this function

        return route_by_regions(project)
    settings = project.route_settings
    colours = colours_in_use(project)
    if not colours:
        nothing = Diagnostic(Severity.INFO, "nothing_to_route", "the project has no stitches")
        return compile_route(
            (), (nothing,), colour_change_cost=settings.colour_change_cost, symmetry=RouteSymmetry()
        )
    analysis = analyse_symmetry(project)
    grid = TravelGrid.for_project(project)
    threads: list[Thread] = []
    diagnostics: list[Diagnostic] = repeat_diagnostics(project, analysis)
    copied: list[str] = []
    re_solved: list[str] = []
    for colour_id in colours:
        ways = colour_lanes(project, colour_id, grid, bands)
        if ways:
            colour_threads, colour_diagnostics = route_colour(
                project, colour_id, grid, first_thread=len(threads), lane_ways=ways
            )
            threads.extend(colour_threads)
            diagnostics.extend(colour_diagnostics)
            continue
        plan = plan_colour(project, colour_id, analysis, grid)
        free: list[PreferredPorts] = []

        def preferred(c: str = colour_id, free: list[PreferredPorts] = free) -> PreferredPorts:
            """The colour sequenced without symmetry, once."""
            if not free:
                free.append(free_ports(project, c, grid))
            return free[0]

        alternative = None
        if plan.ports:
            try:
                alternative = plan_colour(project, colour_id, analysis, grid, preferred=preferred)
            except RoutingError:
                pass  # an alternative whose copies fail a check is only dropped: the default plan stands
            if alternative is not None and (
                alternative.ports == plan.ports or frozenset(alternative.ports) != frozenset(plan.ports)
            ):
                alternative = None  # the same, or it copies other blocks (a copy skipped in one plan only)
        try:
            mirrored = [(way.plan, way.crosses) for way in mirror_plans(project, colour_id, grid, plan, preferred)]
        except RoutingError:
            mirrored = []  # a mirrored copy that fails a check drops the mirrored ways: the plan stands
        colour_threads, colour_diagnostics, kept = _route_planned(
            project, colour_id, grid, len(threads), plan, alternative, mirrored
        )
        threads.extend(colour_threads)
        diagnostics.extend(colour_diagnostics)
        copied.extend(kept.copied)
        re_solved.extend(kept.re_solved)
    symmetry = RouteSymmetry(analysis.info, tuple(copied), tuple(re_solved))
    return compile_route(threads, diagnostics, colour_change_cost=settings.colour_change_cost, symmetry=symmetry)


__all__ = [
    "MAX_IMPROVEMENT_ROUNDS",
    "MAX_LANE_CHOICES",
    "MAX_LANE_STARTS",
    "MAX_MOVED_RUN",
    "NO_LANES",
    "LaneWay",
    "colour_lanes",
    "free_ports",
    "outline_precedence",
    "route_colour",
    "route_project",
]
