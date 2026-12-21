"""Deterministic choice among candidates.

Every choice in stitchroute between equally good options goes through
:func:`pick_best` or :func:`ranked`. Candidates are compared by
``(cost, key)``:

* ``cost`` must be an ``int`` or a tuple of ``int``. Floats are refused, so a
  total cost never depends on the order in which its parts were added.
* ``key`` is the candidate's canonical key (domain objects expose one as
  ``.key``). Two *different* candidates with the same key raise
  :class:`AmbiguousTieError`, because then a tie could be settled by input
  order, which is exactly what must never happen.

The canonical order, used everywhere, is row-major ``(y, x)``; then the port
index of a cell corner in the fixed order NW, NE, SW, SE; then stable ID.
:func:`hole_key` and :func:`port_key` build these keys.

The result therefore depends only on the set of candidates, never on the
order they arrive in, on hash seeds or on dict/set iteration order.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Iterable
from typing import Any, TypeVar

from .errors import AmbiguousTieError
from .geometry import Corner, Hole

T = TypeVar("T")
Cost = int | tuple[int, ...]


def hole_key(hole: Hole) -> tuple[int, int]:
    """Canonical key of a hole: ``(y, x)``."""
    return hole.key


def port_key(cell: tuple[int, int], corner: Corner, stable_id: str = "") -> tuple[int, int, int, str]:
    """Canonical key of a port (a corner of a cell): ``(y, x, port_index, stable_id)``."""
    x, y = cell
    return (y, x, corner.value, stable_id)


def check_cost(cost: object) -> Cost:
    """Return ``cost`` if it is an int or a non-empty tuple of ints, else raise ``TypeError``."""
    if isinstance(cost, int) and not isinstance(cost, bool):
        return cost
    if (
        isinstance(cost, tuple)
        and cost
        and all(isinstance(part, int) and not isinstance(part, bool) for part in cost)
    ):
        return cost
    raise TypeError(
        f"cost must be an int or a non-empty tuple of ints, got {cost!r}"
        " (floats are refused so totals never depend on summation order)"
    )


def _cost_shape(cost: Cost) -> int:
    return -1 if isinstance(cost, int) else len(cost)


def _scored(
    candidates: Iterable[T], cost: Callable[[T], object], key: Callable[[T], Hashable]
) -> list[tuple[Cost, Any, T]]:
    by_key: dict[Hashable, T] = {}
    scored: list[tuple[Cost, Any, T]] = []
    shape: int | None = None
    for candidate in candidates:
        k = key(candidate)
        if k in by_key:
            if by_key[k] == candidate:
                continue  # the same candidate offered twice
            raise AmbiguousTieError(
                f"canonical key {k!r} is shared by {by_key[k]!r} and {candidate!r}"
            )
        by_key[k] = candidate
        c = check_cost(cost(candidate))
        if shape is None:
            shape = _cost_shape(c)
        elif _cost_shape(c) != shape:
            raise TypeError(f"all costs must have the same shape; got {c!r} after shape {shape}")
        scored.append((c, k, candidate))
    return scored


def ranked(
    candidates: Iterable[T], *, cost: Callable[[T], object], key: Callable[[T], Hashable]
) -> list[T]:
    """All distinct candidates, best first, ordered by ``(cost, key)``."""
    scored = _scored(candidates, cost, key)
    scored.sort(key=lambda entry: (entry[0], entry[1]))
    return [candidate for _, _, candidate in scored]


def pick_best(
    candidates: Iterable[T], *, cost: Callable[[T], object], key: Callable[[T], Hashable]
) -> T:
    """The candidate with the lowest ``(cost, key)``. Raises ``ValueError`` if there is none."""
    scored = _scored(candidates, cost, key)
    if not scored:
        raise ValueError("pick_best() needs at least one candidate")
    return min(scored, key=lambda entry: (entry[0], entry[1]))[2]


def canonical_sorted(items: Iterable[T], *, key: Callable[[T], Hashable]) -> list[T]:
    """``items`` sorted by canonical key; distinct items must have distinct keys."""
    return ranked(items, cost=lambda _item: 0, key=key)
