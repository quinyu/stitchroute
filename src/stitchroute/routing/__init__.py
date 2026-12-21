"""Routing engine: turns a project into a route, colour by colour in palette order.

Modules: :mod:`.segments` (atomic front segments), :mod:`.blocks` (blocks,
ports, sequencing, thread splitting), :mod:`.perfect` (perfect stitching of
regions and diagonal chains), :mod:`.travel` (weighted backside travel),
:mod:`.symmetry` (symmetry detection and safe copying of block routes),
:mod:`.compile` (replay steps) and :mod:`.engine` (:func:`route_project`).
Headless.
"""

from .compile import check_compiled, compile_route, compile_steps
from .engine import route_project
from .symmetry import detect_symmetry, split_into_bands

__all__ = ["check_compiled", "compile_route", "compile_steps", "detect_symmetry", "route_project", "split_into_bands"]
