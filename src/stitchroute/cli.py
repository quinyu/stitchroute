"""Command line interface.

``python -m stitchroute.cli validate project.json``
    Check a project file. Exit status 0 valid, 1 invalid, 2 unreadable file
    or wrong command line.

``python -m stitchroute.cli route project.json -o route.json``
    Validate the project, route every colour, check the route against every
    route invariant and write it as deterministic JSON. Exit status 0 routed
    (warnings such as ``perfect_fallback`` are printed but do not fail), 1
    invalid project, project that cannot be routed or invalid route, 2 a file
    could not be read or written or wrong command line.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from stitchroute.core import serialization
from stitchroute.core.errors import ProjectFormatError, RoutingError
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import Project
from stitchroute.core.route import Severity
from stitchroute.routing import check_compiled, route_project


def _summary(project: Project) -> str:
    over = project.route_settings.over_diagonal
    return (
        f"{project.width}x{project.height} cells at {project.fabric_count} stitches per inch,"
        f" {len(project.colours)} colours, {len(project.cells)} full crosses,"
        f" {len(project.ornaments)} ornaments, over-diagonal {over.value} ({over.glyph})"
    )


def _load(path: str) -> Project | int:
    """The project, or the exit status after reporting why it cannot be loaded."""
    try:
        return serialization.load(path)
    except ProjectFormatError as exc:
        print(f"{path}: invalid", file=sys.stderr)
        for problem in exc.problems:
            print(f"  {problem}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"{path}: cannot read: {exc.strerror or exc}", file=sys.stderr)
        return 2


def _validate(args: argparse.Namespace) -> int:
    project = _load(args.project)
    if isinstance(project, int):
        return project
    print(f"{args.project}: valid: {_summary(project)}")
    return 0


def _route(args: argparse.Namespace) -> int:
    project = _load(args.project)
    if isinstance(project, int):
        return project
    try:
        route = route_project(project)
    except RoutingError as exc:
        print(f"{args.project}: cannot route: {exc.message} [{exc.code}]", file=sys.stderr)
        return 1
    issues = validate_route(project, route) + check_compiled(route)
    if issues:
        print(f"{args.project}: the route breaks {len(issues)} route invariant(s); nothing written", file=sys.stderr)
        for issue in issues:
            print(f"  [{issue.code.value}] {issue.message}", file=sys.stderr)
        return 1
    try:
        serialization.save_route(route, args.output)
    except OSError as exc:
        print(f"{args.output}: cannot write: {exc.strerror or exc}", file=sys.stderr)
        return 2
    for diagnostic in route.diagnostics:
        if diagnostic.severity is Severity.WARNING:
            print(f"warning: [{diagnostic.code}] {diagnostic.message}", file=sys.stderr)
    moves = [m for t in route.threads for m in t.backside_moves]
    print(
        f"{args.output}: {len(route.present_colours)} colour(s), {len(route.threads)} thread(s),"
        f" {route.segment_count} front segments, {sum(m.length for m in moves)} travel steps,"
        f" {len(route.steps)} steps, backside cost {sum(t.cost_breakdown.total for t in route.threads)},"
        f" {route.colour_changes} colour change(s) costing {route.colour_change_cost_total}"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m stitchroute.cli", description="stitchroute command line tools")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    validate = commands.add_parser("validate", help="check a project file against the format and model rules")
    validate.add_argument("project", help="path to a project JSON file")
    validate.set_defaults(handler=_validate)
    route = commands.add_parser("route", help="route a one-colour project and write the route as JSON")
    route.add_argument("project", help="path to a project JSON file")
    route.add_argument("-o", "--output", required=True, help="path of the route JSON file to write")
    route.set_defaults(handler=_route)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse exits on --help and on usage errors
        return int(exc.code or 0)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
