"""Headless core of stitchroute: domain model, invariants and serialization.

Nothing in this package imports a GUI toolkit.
"""

from .determinism import canonical_sorted, check_cost, pick_best, ranked
from .errors import (
    AmbiguousTieError,
    ModelError,
    ProjectFormatError,
    RouteInvariantError,
    StitchrouteError,
)
from .geometry import Diagonal, Point, Segment, StepKind, chebyshev, manhattan, step_kind
from .invariants import IssueCode, RouteIssue, check_route, validate_route
from .model import (
    Cell,
    Colour,
    ElementRole,
    Ornament,
    OrnamentKind,
    Project,
    RouteSettings,
    StitchElement,
)
from .route import BacksideMove, NeedleDirection, NeedleStep, Route, RouteStitch, Stitch, Thread
from .serialization import FORMAT_ID, FORMAT_VERSION, dumps, load, loads, save

__all__ = [
    "FORMAT_ID",
    "FORMAT_VERSION",
    "AmbiguousTieError",
    "BacksideMove",
    "Cell",
    "Colour",
    "Diagonal",
    "ElementRole",
    "IssueCode",
    "ModelError",
    "NeedleDirection",
    "NeedleStep",
    "Ornament",
    "OrnamentKind",
    "Point",
    "Project",
    "ProjectFormatError",
    "Route",
    "RouteInvariantError",
    "RouteIssue",
    "RouteSettings",
    "RouteStitch",
    "Segment",
    "StepKind",
    "StitchElement",
    "Stitch",
    "StitchrouteError",
    "Thread",
    "canonical_sorted",
    "chebyshev",
    "check_cost",
    "check_route",
    "dumps",
    "load",
    "loads",
    "manhattan",
    "pick_best",
    "ranked",
    "save",
    "step_kind",
    "validate_route",
]
