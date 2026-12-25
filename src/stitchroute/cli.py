"""Command line interface.

``python -m stitchroute.cli validate project.json``
    Check a project file. Exit status 0 valid, 1 invalid, 2 unreadable file
    or wrong command line.

``python -m stitchroute.cli route project.json -o route.json``
    Validate the project, route every colour, check the route against every
    route invariant and write it as deterministic JSON. Exit status 0 routed
    (warnings such as ``perfect_fallback`` are printed but do not fail), 1
    invalid project, project that cannot be routed or invalid route, 2 a file
    could not be read or written or wrong command line. A project with open
    repeats is routed stretched out (SPEC amendment 17), each part appearing
    as often as the project says or as ``--copies-across`` and
    ``--copies-down`` say, or to as many cells as ``--length-across`` and
    ``--length-down`` say (amendment 26; the only way for open repeats of
    single bands). A project with regions is routed region by region
    (amendment 28); ``--region NAME`` routes that region alone, its route
    checked against the region's stitches.

``python -m stitchroute.cli export-pdf project.json route.json -o out.pdf``
    Validate the project, read the route file, check that the route is a
    complete, valid route of this project, and write the chart and route PDF
    (options ``--step-table``, ``--enlarged``, ``--no-tint``). Exit status 0
    written, 1 invalid project, invalid route file or a route that does not
    fit the project, 2 a file could not be read or written, ReportLab is not
    installed, or wrong command line. A project with open repeats is charted
    stretched out, with the same ``--copies-*`` and ``--length-*`` as the
    route was made with; a route of one region, with the same ``--region``.

``python -m stitchroute.cli split-regions project.json -o out.json``
    Make one region of each shape the stitches make (amendment 28), in place
    of the regions the project has, numbered line by line or named by
    ``--names`` (comma separated, in that order); ``--gap N`` is how many
    empty cells may lie between the stitches of one shape (default 1). Exit
    status 0 written, 1 invalid project or one with open repeats, 2 a file
    could not be read or written or wrong command line.

``python -m stitchroute.cli import-picture chart.gif -o chart.stitchroute.json``
    Make a project of a chart drawn one pixel a cross (GIF, PNG or BMP,
    SPEC amendment 23): each pixel not of the background is a full cross,
    each colour the nearest DMC thread. Options ``--name`` (default: the
    picture's file name), ``--background`` (``auto``, ``none`` or a colour),
    ``--fabric-count`` and ``--crop`` (cut the grid down to the crosses).
    Exit status 0 written, 1 a picture that cannot be read or made a project,
    2 a file could not be read or written or wrong command line.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence

from stitchroute.core import serialization
from stitchroute.core.errors import ModelError, ProjectFormatError, RouteFormatError, RoutingError
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import DEFAULT_FABRIC_COUNT, MAX_GRID_SIZE, Project, RepeatAxis, StretchAlign
from stitchroute.core.route import Severity
from stitchroute.picture_import import BACKGROUND_AUTO, import_picture_file
from stitchroute.pictures import PictureError
from stitchroute.routing import check_compiled, route_project
from stitchroute.routing.regions import region_project, route_region
from stitchroute.selection import MAX_GAP, split_regions
from stitchroute.stretch import Stretched, stretched


def _summary(project: Project) -> str:
    over = project.route_settings.over_diagonal
    text = (
        f"{project.width}x{project.height} cells at {project.fabric_count} stitches per inch,"
        f" {len(project.colours)} colours, {len(project.cells)} full crosses,"
        f" {len(project.ornaments)} ornaments, over-diagonal {over.value} ({over.glyph})"
    )
    for s in project.stretches:
        rows = "rows" if s.axis is RepeatAxis.ACROSS else "columns"
        band = "" if s.band is None else f" {rows} {s.band[0]}-{s.band[1]}"
        how = [s.kind.value]
        if s.align is not StretchAlign.START:
            how.append(s.align.value)
        how.append(f"{s.copies} times" if s.copies is not None else f"{s.length} cells long")
        if s.extent is not None:
            how.append(f"filling half cells {s.extent[0]} to {s.extent[1]}")
        text += f", open repeat {s.axis.value}{band} ({', '.join(how)})"
    if project.regions:
        text += f", {len(project.regions)} region(s): {', '.join(r.name for r in project.regions)}"
    return text


def _region(project: Project, args: argparse.Namespace, path: str) -> Project | int:
    """The part of ``project`` that ``--region`` names (the whole project without it), or the exit status after
    reporting that it has no such region."""
    if args.region is None:
        return project
    if args.region not in [r.name for r in project.regions]:
        names = ", ".join(repr(r.name) for r in project.regions) or "none"
        print(f"{path}: has no region {args.region!r} (its regions: {names})", file=sys.stderr)
        return 2
    return region_project(project, args.region)


def _stretched(project: Project, args: argparse.Namespace, path: str) -> Stretched | int:
    """The project stretched out for its open repeats, or the exit status after reporting why it cannot be."""
    copies = {
        axis: n
        for axis, n in ((RepeatAxis.ACROSS, args.copies_across), (RepeatAxis.DOWN, args.copies_down))
        if n is not None
    }
    lengths = {
        axis: n
        for axis, n in ((RepeatAxis.ACROSS, args.length_across), (RepeatAxis.DOWN, args.length_down))
        if n is not None
    }
    for option, given in (("copies", copies), ("length", lengths)):
        for axis in given:
            if not any(s.axis is axis for s in project.stretches):
                print(
                    f"{path}: has no open repeat {axis.value}; --{option}-{axis.value} does not apply", file=sys.stderr
                )
                return 1
    for axis in copies:
        if axis in lengths:
            print(f"{path}: give --copies-{axis.value} or --length-{axis.value}, not both", file=sys.stderr)
            return 1
        if any(s.axis is axis and s.band is not None for s in project.stretches):
            print(
                f"{path}: its open repeats {axis.value} are of single bands, which take --length-{axis.value}, not"
                f" --copies-{axis.value}",
                file=sys.stderr,
            )
            return 1
    try:
        _check_lengths(project, lengths)
        result = stretched(project, copies=copies, lengths=lengths)
    except ModelError as exc:
        print(f"{path}: cannot stretch the open repeats: {exc}", file=sys.stderr)
        return 1
    if project.stretches:
        print(f"{path}: open repeats stretched out to {result.project.width}x{result.project.height} cells")
    return result


def _check_lengths(project: Project, lengths: dict[RepeatAxis, int]) -> None:
    """Refuse a stitched length that the project's rules would refuse (shorter than the canvas, or too long)."""
    for axis, length in lengths.items():
        canvas = project.width if axis is RepeatAxis.ACROSS else project.height
        if not canvas <= length <= MAX_GRID_SIZE:
            raise ModelError(
                f"a stitched length {axis.value} is {canvas} to {MAX_GRID_SIZE} cells on this canvas, not {length}"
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
    loaded = _load(args.project)
    if isinstance(loaded, int):
        return loaded
    stretch = _stretched(loaded, args, args.project)
    if isinstance(stretch, int):
        return stretch
    project = stretch.project if loaded.stretches else loaded  # the copy keeps no kept repeats or regions
    part = _region(project, args, args.project)
    if isinstance(part, int):
        return part
    try:
        if args.region is not None:
            route = route_region(project, args.region)
        else:
            route = route_project(project, bands=stretch.bands)
    except RoutingError as exc:
        print(f"{args.project}: cannot route: {exc.message} [{exc.code}]", file=sys.stderr)
        return 1
    project = part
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


MAX_LISTED = 20  # route problems listed by export-pdf; a route of another project breaks every segment


def _write_bytes_atomically(path: str, data: bytes) -> None:
    temporary = f"{path}.tmp"
    try:
        with open(temporary, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        if os.path.isfile(temporary):
            os.remove(temporary)  # leave nothing behind
        raise


def _export_pdf(args: argparse.Namespace) -> int:
    try:
        from stitchroute.export.layout import plan_document
        from stitchroute.export.pdf import render_pdf
    except ImportError as exc:
        print(f"export-pdf needs ReportLab ({exc}): pip install 'stitchroute[pdf]'", file=sys.stderr)
        return 2
    loaded = _load(args.project)
    if isinstance(loaded, int):
        return loaded
    stretch = _stretched(loaded, args, args.project)
    if isinstance(stretch, int):
        return stretch
    project = _region(stretch.project if loaded.stretches else loaded, args, args.project)
    if isinstance(project, int):
        return project
    try:
        route = serialization.load_route(args.route)
    except RouteFormatError as exc:
        print(f"{args.route}: invalid route file", file=sys.stderr)
        for problem in exc.problems:
            print(f"  {problem}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"{args.route}: cannot read: {exc.strerror or exc}", file=sys.stderr)
        return 2
    issues = validate_route(project, route) + check_compiled(route)
    if issues:
        print(
            f"{args.route}: not a valid route of {args.project}: {len(issues)} route invariant(s) broken;"
            " nothing written",
            file=sys.stderr,
        )
        for issue in issues[:MAX_LISTED]:
            print(f"  [{issue.code.value}] {issue.message}", file=sys.stderr)
        if len(issues) > MAX_LISTED:
            print(f"  ... and {len(issues) - MAX_LISTED} more", file=sys.stderr)
        return 1
    plan = plan_document(project, route, step_table=args.step_table, enlarged=args.enlarged)
    data = render_pdf(project, route, tint=not args.no_tint, plan=plan)
    try:
        _write_bytes_atomically(args.output, data)
    except OSError as exc:
        print(f"{args.output}: cannot write: {exc.strerror or exc}", file=sys.stderr)
        return 2
    counts = {kind: len(plan.of_kind(kind)) for kind in ("chart", "route", "report", "steps")}
    print(
        f"{args.output}: {len(plan.pages)} pages: cover, {counts['chart']} chart, {counts['route']} route,"
        f" {counts['report']} report" + (f", {counts['steps']} step table" if counts["steps"] else "")
    )
    return 0


def _split_regions(args: argparse.Namespace) -> int:
    project = _load(args.project)
    if isinstance(project, int):
        return project
    names = [n.strip() for n in args.names.split(",")] if args.names else None
    try:
        project.regions = split_regions(project, args.gap, names)
    except (ModelError, ValueError) as exc:
        print(f"{args.project}: cannot split into regions: {exc}", file=sys.stderr)
        return 1
    try:
        serialization.save(project, args.output)
    except OSError as exc:
        print(f"{args.output}: cannot write: {exc.strerror or exc}", file=sys.stderr)
        return 2
    print(f"{args.output}: {len(project.regions)} region(s): {', '.join(r.name for r in project.regions) or 'none'}")
    return 0


def _gap(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a whole number: {text!r}") from None
    if not 0 <= value <= MAX_GAP:
        raise argparse.ArgumentTypeError(f"a gap is 0 to {MAX_GAP} empty cells, not {value}")
    return value


def _import_picture(args: argparse.Namespace) -> int:
    try:
        result = import_picture_file(
            args.picture, name=args.name, background=args.background, fabric_count=args.fabric_count, crop=args.crop
        )
    except OSError as exc:
        print(f"{args.picture}: cannot read: {exc.strerror or exc}", file=sys.stderr)
        return 2
    except (PictureError, ModelError) as exc:
        print(f"{args.picture}: cannot make a project of it: {exc}", file=sys.stderr)
        return 1
    try:
        serialization.save(result.project, args.output)
    except OSError as exc:
        print(f"{args.output}: cannot write: {exc.strerror or exc}", file=sys.stderr)
        return 2
    print(f"{args.output}: {result.summary()}")
    return 0


def _fabric_count(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a whole number: {text!r}") from None
    if value < 1:
        raise argparse.ArgumentTypeError(f"a fabric count is at least 1 stitch per inch, not {value}")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m stitchroute.cli", description="stitchroute command line tools")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    validate = commands.add_parser("validate", help="check a project file against the format and model rules")
    validate.add_argument("project", help="path to a project JSON file")
    validate.set_defaults(handler=_validate)
    route = commands.add_parser("route", help="route a project and write the route as JSON")
    route.add_argument("project", help="path to a project JSON file")
    route.add_argument("-o", "--output", required=True, help="path of the route JSON file to write")
    route.add_argument("--region", metavar="NAME", help="route this region of the project alone")
    _copies_options(route)
    route.set_defaults(handler=_route)
    export = commands.add_parser("export-pdf", help="write the chart and route of a routed project as PDF")
    export.add_argument("project", help="path to a project JSON file")
    export.add_argument("route", help="path to a route JSON file of that project (from the route command)")
    export.add_argument("-o", "--output", required=True, help="path of the PDF file to write")
    export.add_argument("--step-table", action="store_true", help="add an appendix listing every needle step")
    export.add_argument(
        "--enlarged", action="store_true", help="add 12 mm pages for each thread with every stitch numbered"
    )
    export.add_argument("--no-tint", action="store_true", help="draw chart symbols on white, without colour tint")
    export.add_argument("--region", metavar="NAME", help="chart this region alone, for a route of it alone")
    _copies_options(export)
    export.set_defaults(handler=_export_pdf)
    split = commands.add_parser("split-regions", help="make one region of each shape the stitches make")
    split.add_argument("project", help="path to a project JSON file")
    split.add_argument("-o", "--output", required=True, help="path of the project JSON file to write")
    split.add_argument(
        "--gap", type=_gap, default=1, metavar="N",
        help=f"empty cells that may lie between the stitches of one shape, 0 to {MAX_GAP} (default: 1)",
    )
    split.add_argument("--names", metavar="A,B,...", help="the regions' names in line order (default: 1, 2, 3, ...)")
    split.set_defaults(handler=_split_regions)
    picture = commands.add_parser(
        "import-picture", help="make a project of a chart drawn one pixel a cross (GIF, PNG or BMP)"
    )
    picture.add_argument("picture", help="path to the picture file")
    picture.add_argument("-o", "--output", required=True, help="path of the project JSON file to write")
    picture.add_argument("--name", help="the project's name (default: the picture's file name without its suffix)")
    picture.add_argument(
        "--background",
        default=BACKGROUND_AUTO,
        metavar="COLOUR",
        help="pixels left empty besides transparent ones: auto (the lightest colour, unless the picture has"
        " transparent pixels), none, or a colour such as #ffffff (default: auto)",
    )
    picture.add_argument(
        "--fabric-count", type=_fabric_count, default=DEFAULT_FABRIC_COUNT, metavar="N",
        help=f"stitches per inch (default: {DEFAULT_FABRIC_COUNT})",
    )
    picture.add_argument("--crop", action="store_true", help="cut the grid down to the crosses, dropping margins")
    picture.set_defaults(handler=_import_picture)
    return parser


def _copies(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a whole number: {text!r}") from None
    if value < 1:
        raise argparse.ArgumentTypeError(f"a part appears at least once, not {value}")
    return value


def _length(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a whole number: {text!r}") from None
    if value < 1:
        raise argparse.ArgumentTypeError(f"a stitched length is at least one cell, not {value}")
    return value


def _copies_options(parser: argparse.ArgumentParser) -> None:
    for axis in ("across", "down"):
        parser.add_argument(
            f"--copies-{axis}",
            type=_copies,
            metavar="N",
            help=f"how many times the open repeat {axis} shows its part (default: as saved in the project)",
        )
    for axis in ("across", "down"):
        parser.add_argument(
            f"--length-{axis}",
            type=_length,
            metavar="CELLS",
            help=f"how many cells the stitched pattern takes {axis}, its open repeats cut where that falls"
            " (default: as saved in the project)",
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse exits on --help and on usage errors
        return int(exc.code or 0)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
