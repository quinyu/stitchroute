"""Command line interface: ``python -m stitchroute.cli validate project.json``.

Output is deterministic. Exit status: 0 valid, 1 invalid project, 2 the file
could not be read or the command line is wrong.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from stitchroute.core import serialization
from stitchroute.core.errors import ProjectFormatError
from stitchroute.core.model import Project


def _summary(project: Project) -> str:
    over = project.route_settings.over_diagonal
    return (
        f"{project.width}x{project.height} cells at {project.fabric_count} stitches per inch,"
        f" {len(project.colours)} colours, {len(project.cells)} full crosses,"
        f" {len(project.ornaments)} ornaments, over-diagonal {over.value} ({over.glyph})"
    )


def _validate(args: argparse.Namespace) -> int:
    try:
        project = serialization.load(args.project)
    except ProjectFormatError as exc:
        print(f"{args.project}: invalid", file=sys.stderr)
        for problem in exc.problems:
            print(f"  {problem}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"{args.project}: cannot read: {exc.strerror or exc}", file=sys.stderr)
        return 2
    print(f"{args.project}: valid: {_summary(project)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m stitchroute.cli", description="stitchroute command line tools")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    validate = commands.add_parser("validate", help="check a project file against the format and model rules")
    validate.add_argument("project", help="path to a project JSON file")
    validate.set_defaults(handler=_validate)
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
