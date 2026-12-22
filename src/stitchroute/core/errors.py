"""Exception types raised by the stitchroute core."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .invariants import RouteIssue


class StitchrouteError(Exception):
    """Base class for all stitchroute errors."""


class ModelError(StitchrouteError, ValueError):
    """An operation would break a domain-model invariant.

    Model objects check their invariants when they are created or changed, so
    a model that exists is always valid.
    """


class ProjectFormatError(StitchrouteError):
    """A project file cannot be loaded. ``problems`` lists every problem found."""

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems: tuple[str, ...] = tuple(problems)
        count = len(self.problems)
        header = f"invalid project file ({count} problem{'s' if count != 1 else ''})"
        super().__init__("\n  ".join([header + ":", *self.problems]))


class RouteFormatError(StitchrouteError):
    """A route file cannot be loaded. ``problems`` lists every problem found."""

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems: tuple[str, ...] = tuple(problems)
        count = len(self.problems)
        header = f"invalid route file ({count} problem{'s' if count != 1 else ''})"
        super().__init__("\n  ".join([header + ":", *self.problems]))


class RouteInvariantError(StitchrouteError):
    """A route breaks one or more route invariants. ``issues`` lists them all."""

    def __init__(self, issues: Iterable[RouteIssue]) -> None:
        self.issues: tuple[RouteIssue, ...] = tuple(issues)
        lines = [f"[{issue.code.value}] {issue.message}" for issue in self.issues]
        super().__init__("\n  ".join([f"route breaks {len(lines)} invariant(s):", *lines]))


class AmbiguousTieError(StitchrouteError):
    """Two different candidates share a canonical key, so a tie could not be broken."""


class RoutingError(StitchrouteError):
    """The router cannot route a project. ``code`` names the reason, for example ``perfect_construction_failed``."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")
