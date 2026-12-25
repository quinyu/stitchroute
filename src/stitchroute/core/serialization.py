"""JSON save and load for projects (format ``stitchroute.project``, schema version 7; versions 2 to 6 are read
too).

Saving is deterministic: the same project content always gives byte-identical
output, whatever order it was edited in. Cells are written row-major,
ornaments in canonical order, the palette in palette order, and keys in a
fixed order. One record is written per line so files diff well.

Loading is strict. Unknown keys, duplicate keys, wrong types, duplicate cells
and anything the domain model refuses are errors; a
:class:`ProjectFormatError` lists every problem found, each with a JSON path.
A cell cannot carry its own over/under orientation: the only place it can be
set is ``route_settings.over_diagonal``, which is required. ``symmetry`` is
reserved and must be ``null``: symmetry is derived from the pattern, not stored.
``repeats`` (schema version 3, amendment 13) lists the repeats made in the
editor, kept for routing; a version 2 file has none and no ``repeats`` key.
A colour's ``anchor_code`` (schema version 4, amendment 16) is its Anchor
thread number; files of versions 2 and 3 have no such key. ``open_repeats``
(schema version 5, amendment 17) lists the open repeats, at most one in each
direction; files of earlier versions have none and no such key. So does
``route_settings.open_repeats`` (schema version 5, amendment 18), how their
copies are worked: ``unit_by_unit`` if omitted, ``out_and_back`` or
``stencil_by_stencil`` (amendment 19). Schema version 6 (amendment 26) lets
an open repeat cover one ``band`` of rows or columns, fill an ``extent``,
``align`` its copies and give the stitched ``length`` in place of
``copies``, all optional; a project that uses none of them is written as
version 5, so that earlier builds still read it. Schema version 7
(amendment 28) adds ``regions``, the parts of the pattern routed each on its
own, each a ``name`` and its cells as ``rows``: runs ``[y, first x, last x]``
row by row and left to right, each as long as it goes. The key is written
only for a project with regions, which is then version 7; others are written
as before.

Routes are written as format ``stitchroute.route``, schema version 3, by
:func:`dumps_route` and :func:`save_route`, in the same deterministic layout,
and read back by :func:`loads_route` and :func:`load_route`; a route by
regions (amendment 28) is written as version 4, which gives each thread of a
region its ``region``. Reading is
strict in the same way, and every derived field (the summary, move lengths and
costs, step references) must be exactly what the writer would produce for the
route read: writing a loaded route gives the same text.
"""

from __future__ import annotations

import dataclasses
import json
import os
from enum import Enum
from pathlib import Path
from typing import Any

from .errors import ModelError, ProjectFormatError, RouteFormatError
from .geometry import Diagonal, Hole
from .model import (
    BandSymmetry,
    Colour,
    Generator,
    GeneratorKind,
    MAX_GRID_SIZE,
    MotifRepeatType,
    OpenRepeatRouting,
    Ornament,
    OrnamentKind,
    Project,
    Region,
    Repeat,
    RepeatAxis,
    RepeatKind,
    RouteSettings,
    RoutingMode,
    Segment,
    SegmentKind,
    SegmentRole,
    Stretch,
    StretchAlign,
    SymmetryInfo,
)
from .route import (
    BacksideMove,
    CostBreakdown,
    Diagnostic,
    NeedleStep,
    NeedleStepKind,
    Route,
    RouteSymmetry,
    Severity,
    StepFlag,
    Thread,
)

FORMAT_ID = "stitchroute.project"
SCHEMA_VERSION = 7
#: Older project schema versions this build still reads.
READABLE_SCHEMA_VERSIONS = (2, 3, 4, 5, 6, 7)

_TOP_KEYS = (
    "format",
    "schema_version",
    "name",
    "width",
    "height",
    "fabric_count",
    "colours",
    "cells",
    "ornaments",
    "route_settings",
    "symmetry",
)
_REPEAT_KEYS = ("axis", "kind", "start", "end", "band", "extent")
_REGION_KEYS = ("name", "rows")
_OPEN_REPEAT_KEYS = ("axis", "kind", "start", "end")
#: Keys of an open repeat from schema version 6 (amendment 26), each written only where it is not the default.
_OPEN_REPEAT_LATER = ("band", "extent", "align", "length")
_SETTINGS_FIELDS = tuple(f.name for f in dataclasses.fields(RouteSettings))
_SETTINGS_ENUMS: dict[str, type[Enum]] = {
    "over_diagonal": Diagonal,
    "routing_mode": RoutingMode,
    "open_repeats": OpenRepeatRouting,
}


# -- writing --------------------------------------------------------------


def project_to_dict(project: Project) -> dict[str, Any]:
    settings = project.route_settings
    settings_doc: dict[str, Any] = {}
    for name in _SETTINGS_FIELDS:
        value = getattr(settings, name)
        settings_doc[name] = value.value if isinstance(value, Enum) else value
    return {
        "format": FORMAT_ID,
        "schema_version": _version_needed(project),
        "name": project.name,
        "width": project.width,
        "height": project.height,
        "fabric_count": project.fabric_count,
        "colours": [
            {
                "id": c.id,
                "name": c.name,
                "rgb": c.rgb,
                "symbol": c.symbol,
                "dmc_code": c.dmc_code,
                "anchor_code": c.anchor_code,
            }
            for c in project.colours
        ],
        "cells": [{"x": c.x, "y": c.y, "colour": c.colour_id} for c in project.cells],
        "ornaments": [
            {
                "id": o.id,
                "kind": o.kind.value,
                "colour": o.colour_id,
                "p1": [o.p1.x, o.p1.y],
                "p2": [o.p2.x, o.p2.y],
            }
            for o in project.ornaments
        ],
        "route_settings": settings_doc,
        "symmetry": None,
        "repeats": [
            {
                "axis": r.axis.value,
                "kind": r.kind.value,
                "start": r.start,
                "end": r.end,
                "band": list(r.band),
                "extent": list(r.extent),
            }
            for r in project.repeats
        ],
        "open_repeats": [_open_repeat_doc(s) for s in project.stretches],
        **({"regions": [{"name": g.name, "rows": [list(run) for run in g.runs()]} for g in project.regions]}
           if project.regions else {}),
    }


def _uses_version_6(stretch: Stretch) -> bool:
    return (
        stretch.band is not None
        or stretch.extent is not None
        or stretch.align is not StretchAlign.START
        or stretch.length is not None
    )


def _version_needed(project: Project) -> int:
    """The schema version written: 7 for a project with regions, 6 where an open repeat uses its keys, else 5,
    which earlier builds read."""
    if project.regions:
        return 7
    return 6 if any(_uses_version_6(s) for s in project.stretches) else 5


def _open_repeat_doc(s: Stretch) -> dict[str, Any]:
    doc: dict[str, Any] = {"axis": s.axis.value, "kind": s.kind.value, "start": s.start, "end": s.end}
    if s.copies is not None:
        doc["copies"] = s.copies
    if s.band is not None:
        doc["band"] = list(s.band)
    if s.extent is not None:
        doc["extent"] = list(s.extent)
    if s.align is not StretchAlign.START:
        doc["align"] = s.align.value
    if s.length is not None:
        doc["length"] = s.length
    return doc


def dumps(project: Project) -> str:
    """The project as JSON text, ending in a newline."""
    return _format(project_to_dict(project), 0) + "\n"


def save(project: Project, path: str | os.PathLike[str]) -> None:
    """Write the project to ``path``, replacing the file only once the new text is fully written."""
    _write_atomically(path, dumps(project))


def _write_atomically(path: str | os.PathLike[str], text: str) -> None:
    target = Path(path)
    temporary = target.with_name(target.name + ".tmp")
    try:
        with open(temporary, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    except BaseException:
        if temporary.is_file():
            temporary.unlink()  # leave nothing behind
        raise


ROUTE_FORMAT_ID = "stitchroute.route"
ROUTE_SCHEMA_VERSION = 4
#: Route schema versions this build reads: 4 only for a route by regions (amendment 28), whose threads name theirs.
READABLE_ROUTE_SCHEMA_VERSIONS = (3, 4)


def _hole(hole: Hole | None) -> list[int] | None:
    return None if hole is None else [hole.x, hole.y]


def _segment_doc(segment: Segment) -> dict[str, Any]:
    return {
        "type": "segment",
        "kind": segment.kind.value,
        "cell": None if segment.cell is None else list(segment.cell),
        "colour": segment.colour_id,
        "role": segment.role.value,
        "p1": _hole(segment.p1),
        "p2": _hole(segment.p2),
        "orientation": None if segment.orientation is None else segment.orientation.value,
    }


def _move_doc(move: BacksideMove) -> dict[str, Any]:
    return {
        "type": "backside_move",
        "p1": _hole(move.p1),
        "p2": _hole(move.p2),
        "length": move.length,
        "diagonal": move.diagonal,
        "cost": move.cost,
        "path": [_hole(h) for h in move.path],
        "step_costs": list(move.step_costs),
    }


def _generator_doc(generator: Generator) -> dict[str, Any]:
    return {
        "id": generator.id,
        "kind": generator.kind.value,
        "vector": None if generator.vector is None else list(generator.vector),
        "axis": None if generator.axis is None else list(generator.axis),
        "orientation_sign": generator.orientation_sign,
        "preserves_all_colours": generator.preserves_all_colours,
        "colour_id": generator.colour_id,
    }


def _symmetry_doc(symmetry: RouteSymmetry | None) -> dict[str, Any] | None:
    if symmetry is None:
        return None
    bands = [
        {
            "band_id": band.band_id,
            "y_range": list(band.y_range),
            "x_range": list(band.x_range),
            "primitive_generators": [_generator_doc(g) for g in band.primitive_generators],
            "composite_translation": (
                None if band.composite_translation is None else _generator_doc(band.composite_translation)
            ),
            "motif_repeat_type": band.motif_repeat_type.value,
            "route_copy_generators": [_generator_doc(g) for g in band.route_copy_generators],
            "re_solve_generators": [_generator_doc(g) for g in band.re_solve_generators],
            "self_symmetric_components": list(band.self_symmetric_components),
        }
        for band in symmetry.info.bands
    ]
    return {
        "bands": bands,
        "global_generators": [_generator_doc(g) for g in symmetry.info.global_generators],
        "copied_blocks": list(symmetry.copied_blocks),
        "re_solved_blocks": list(symmetry.re_solved_blocks),
        "self_symmetric_components": list(symmetry.self_symmetric_components),
    }


def route_to_dict(route: Route) -> dict[str, Any]:
    """The route as plain data. A step's ``segment`` names the thread and item it stitches."""
    refs: list[dict[str, int] | None] = []
    for t, thread in enumerate(route.threads):
        refs.append(None)  # thread_start
        for i, item in enumerate(thread.items):
            if isinstance(item, Segment):
                refs.append({"thread": t, "item": i})
            else:
                refs.extend([None] * item.length)
        refs.append(None)  # thread_end
    if len(refs) != len(route.steps):
        refs = [None] * len(route.steps)  # steps not compiled from these threads; no references
    steps = []
    for step, ref in zip(route.steps, refs):
        if step.kind is not NeedleStepKind.FRONT_STITCH:
            ref = None
        steps.append(
            {
                "kind": step.kind.value,
                "colour": step.colour_id,
                "p1": _hole(step.p1),
                "p2": _hole(step.p2),
                "segment": ref,
                "cost": step.cost,
                "flags": [f.value for f in step.flags],
            }
        )
    threads = []
    for thread in route.threads:
        b = thread.cost_breakdown
        threads.append(
            {
                "colour": thread.colour_id,
                **({"region": thread.region} if thread.region is not None else {}),
                "cost_breakdown": {
                    "step_cost": b.step_cost,
                    "diagonal_penalty": b.diagonal_penalty,
                    "long_jump_penalty": b.long_jump_penalty,
                    "empty_cell_penalty": b.empty_cell_penalty,
                    "total": b.total,
                },
                "items": [_segment_doc(x) if isinstance(x, Segment) else _move_doc(x) for x in thread.items],
            }
        )
    moves = [m for t in route.threads for m in t.backside_moves]
    return {
        "format": ROUTE_FORMAT_ID,
        "schema_version": ROUTE_SCHEMA_VERSION if any(t.region is not None for t in route.threads) else 3,
        "summary": {
            "threads": len(route.threads),
            "front_segments": route.segment_count,
            "backside_moves": len(moves),
            "travel_steps": sum(m.length for m in moves),
            "steps": len(route.steps),
            "backside_cost": sum(t.cost_breakdown.total for t in route.threads),
            "present_colours": list(route.present_colours),
            "colour_changes": route.colour_changes,
            "colour_change_cost": route.colour_change_cost,
            "colour_change_cost_total": route.colour_change_cost_total,
        },
        "symmetry": _symmetry_doc(route.symmetry),
        "threads": threads,
        "steps": steps,
        "diagnostics": [{"severity": d.severity.value, "code": d.code, "message": d.message} for d in route.diagnostics],
    }


def _format_route(value: Any, depth: int) -> str:
    # Like _format, but a thread's items and the step list are one record per line.
    pad = "  " * depth
    if isinstance(value, dict) and value.get("format") == ROUTE_FORMAT_ID:
        lines = []
        for key, item in value.items():
            if key == "threads":
                body = "[]" if not item else (
                    "[\n" + ",\n".join(_format_thread(t, depth + 2) for t in item) + "\n" + pad + "  ]"
                )
            elif key == "symmetry" and item is not None:
                body = _format_symmetry(item, depth + 1)
            else:
                body = _format(item, depth + 1)
            lines.append(f"{pad}  {_compact(key)}: {body}")
        return "{\n" + ",\n".join(lines) + "\n" + pad + "}"
    return _format(value, depth)


def _format_symmetry(symmetry: dict[str, Any], depth: int) -> str:
    # Each band is an object with one key per line; generator lists hold one generator per line.
    pad = "  " * depth
    lines = []
    for key, item in symmetry.items():
        if key == "bands" and item:
            bands = []
            for band in item:
                band_pad = pad + "    "
                fields = [
                    f"{band_pad}  {_compact(k)}: {_compact(v) if not isinstance(v, list) else _format(v, depth + 3)}"
                    for k, v in band.items()
                ]
                bands.append(band_pad + "{\n" + ",\n".join(fields) + "\n" + band_pad + "}")
            body = "[\n" + ",\n".join(bands) + "\n" + pad + "  ]"
        else:
            body = _format(item, depth + 1)
        lines.append(f"{pad}  {_compact(key)}: {body}")
    return "{\n" + ",\n".join(lines) + "\n" + pad + "}"


def _format_thread(thread: dict[str, Any], depth: int) -> str:
    pad = "  " * depth
    lines = [
        f"{pad}  {_compact('colour')}: {_compact(thread['colour'])}",
        *([f"{pad}  {_compact('region')}: {_compact(thread['region'])}"] if "region" in thread else []),
        f"{pad}  {_compact('cost_breakdown')}: {_compact(thread['cost_breakdown'])}",
        f"{pad}  {_compact('items')}: {_format(thread['items'], depth + 1)}",
    ]
    return pad + "{\n" + ",\n".join(lines) + "\n" + pad + "}"


def dumps_route(route: Route) -> str:
    """The route as JSON text, ending in a newline. Deterministic."""
    return _format_route(route_to_dict(route), 0) + "\n"


def save_route(route: Route, path: str | os.PathLike[str]) -> None:
    """Write the route to ``path``, replacing the file only once the new text is fully written."""
    _write_atomically(path, dumps_route(route))


def _compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(", ", ": "))


def _format(value: Any, depth: int) -> str:
    pad = "  " * depth
    if isinstance(value, dict):
        if not value:
            return "{}"
        lines = [f"{pad}  {_compact(k)}: {_format(v, depth + 1)}" for k, v in value.items()]
        return "{\n" + ",\n".join(lines) + "\n" + pad + "}"
    if isinstance(value, list):
        if not value:
            return "[]"
        if not any(isinstance(item, (dict, list)) for item in value):
            return _compact(value)
        lines = [f"{pad}  {_compact(item)}" for item in value]
        return "[\n" + ",\n".join(lines) + "\n" + pad + "]"
    return _compact(value)


# -- reading --------------------------------------------------------------


class _DuplicateKeyError(Exception):
    pass


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateKeyError(key)
        result[key] = value
    return result


def _reject_constant(name: str) -> Any:
    raise ValueError(f"{name} is not allowed")


def loads(text: str) -> Project:
    try:
        data = json.loads(text, object_pairs_hook=_reject_duplicate_keys, parse_constant=_reject_constant)
    except _DuplicateKeyError as exc:
        raise ProjectFormatError([f"$: duplicate key {exc.args[0]!r}"]) from None
    except ValueError as exc:  # includes json.JSONDecodeError
        raise ProjectFormatError([f"$: invalid JSON: {exc}"]) from None
    except RecursionError:
        raise ProjectFormatError(["$: invalid JSON: nested too deeply"]) from None
    return project_from_dict(data)


def load(path: str | os.PathLike[str]) -> Project:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ProjectFormatError([f"$: the file is not UTF-8 text ({exc.reason} at byte {exc.start})"]) from None
    return loads(text)


class _Reader:
    """Collects problems, each tagged with a JSON path."""

    def __init__(self, error: type[ProjectFormatError] | type[RouteFormatError] = ProjectFormatError) -> None:
        self.problems: list[str] = []
        self.error = error

    def problem(self, path: str, message: str) -> None:
        self.problems.append(f"{path}: {message}")

    def fail_if_problems(self) -> None:
        if self.problems:
            raise self.error(self.problems)

    def obj(self, value: Any, path: str, required: tuple[str, ...], optional: tuple[str, ...] = ()) -> bool:
        if not isinstance(value, dict):
            self.problem(path, f"expected an object, got {_describe(value)}")
            return False
        ok = True
        for key in required:
            if key not in value:
                self.problem(path, f"missing key {key!r}")
                ok = False
        for key in value:
            if key not in required and key not in optional:
                self.problem(f"{path}.{key}", "unknown key")
                ok = False
        return ok

    def as_int(self, value: Any, path: str) -> int | None:
        if isinstance(value, bool) or not isinstance(value, int):
            self.problem(path, f"expected an integer, got {_describe(value)}")
            return None
        return value

    def as_str(self, value: Any, path: str) -> str | None:
        if not isinstance(value, str):
            self.problem(path, f"expected a string, got {_describe(value)}")
            return None
        return value

    def as_bool(self, value: Any, path: str) -> bool | None:
        if not isinstance(value, bool):
            self.problem(path, f"expected true or false, got {_describe(value)}")
            return None
        return value

    def as_list(self, value: Any, path: str) -> list[Any]:
        if not isinstance(value, list):
            self.problem(path, f"expected an array, got {_describe(value)}")
            return []
        return value

    def as_pair(self, value: Any, path: str) -> tuple[int, int] | None:
        if not (isinstance(value, list) and len(value) == 2):
            self.problem(path, f"expected [first, last], got {_describe(value)}")
            return None
        a, b = self.as_int(value[0], f"{path}[0]"), self.as_int(value[1], f"{path}[1]")
        return None if a is None or b is None else (a, b)

    def as_hole(self, value: Any, path: str) -> Hole | None:
        if not (isinstance(value, list) and len(value) == 2):
            self.problem(path, f"expected [x, y], got {_describe(value)}")
            return None
        x, y = self.as_int(value[0], f"{path}[0]"), self.as_int(value[1], f"{path}[1]")
        if x is None or y is None:
            return None
        return Hole(x, y)

    def as_enum(self, enum: type[Enum], value: Any, path: str) -> Any:
        try:
            return enum(value)
        except ValueError:
            choices = " or ".join(repr(member.value) for member in enum)
            self.problem(path, f"expected {choices}, got {_describe(value)}")
            return None


def _describe(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "a boolean"
    if isinstance(value, (int, float)):
        return f"the number {value!r}"
    if isinstance(value, str):
        return f"the string {value!r}"
    if isinstance(value, list):
        return "an array"
    return "an object"


def project_from_dict(data: Any) -> Project:
    """Build a project from a parsed JSON document, or raise :class:`ProjectFormatError`."""
    r = _Reader()
    if not r.obj(data, "$", _TOP_KEYS, ("repeats", "open_repeats", "regions")):
        r.fail_if_problems()
    if data["format"] != FORMAT_ID:
        r.problem("$.format", f"expected {FORMAT_ID!r}, got {_describe(data['format'])}")
    version = r.as_int(data["schema_version"], "$.schema_version")
    readable = ", ".join(str(v) for v in READABLE_SCHEMA_VERSIONS[:-1]) + f" and {READABLE_SCHEMA_VERSIONS[-1]}"
    if version is not None and version > SCHEMA_VERSION:
        r.problem(
            "$.schema_version",
            f"schema version {version} was written by a newer stitchroute; this build reads versions {readable}",
        )
    elif version is not None and version not in READABLE_SCHEMA_VERSIONS:
        r.problem("$.schema_version", f"unsupported schema version {version}; this build reads versions {readable}")
    elif version is not None:  # every key out of place for this version
        if version == 2 and "repeats" in data:
            r.problem("$.repeats", "schema version 2 has no repeats; write version 3 or later")
        if version >= 3 and "repeats" not in data:
            r.problem("$", f"missing key 'repeats' (schema version {version})")
        if version < 5 and "open_repeats" in data:
            r.problem("$.open_repeats", f"schema version {version} has no open repeats; write version 5 or later")
        if version >= 5 and "open_repeats" not in data:
            r.problem("$", f"missing key 'open_repeats' (schema version {version})")
        if version < 7 and "regions" in data:
            r.problem("$.regions", f"schema version {version} has no regions; write version 7 or later")
    r.fail_if_problems()  # do not guess at the layout of another format or version

    name = r.as_str(data["name"], "$.name")
    width = r.as_int(data["width"], "$.width")
    height = r.as_int(data["height"], "$.height")
    fabric_count = r.as_int(data["fabric_count"], "$.fabric_count")
    settings = _read_settings(r, data["route_settings"], "$.route_settings", version)
    if data["symmetry"] is not None:
        r.problem("$.symmetry", "is reserved and must be null: symmetry is derived from the pattern, not stored")
    if width is None or height is None:
        r.fail_if_problems()
    try:
        project = Project(width, height, route_settings=settings)
    except ModelError as exc:
        width_ok = 1 <= width <= MAX_GRID_SIZE
        raise ProjectFormatError([*r.problems, f"{'$.height' if width_ok else '$.width'}: {exc}"]) from None
    for key, value in (("name", name), ("fabric_count", fabric_count)):
        if value is not None:
            try:
                setattr(project, key, value)
            except ModelError as exc:
                r.problem(f"$.{key}", str(exc))

    for i, item in enumerate(r.as_list(data["colours"], "$.colours")):
        path = f"$.colours[{i}]"
        optional = ("dmc_code", "anchor_code") if version is not None and version >= 4 else ("dmc_code",)
        if not r.obj(item, path, ("id", "name", "rgb", "symbol"), optional):
            continue
        try:
            project.add_colour(
                Colour(item["id"], item["name"], item["rgb"], item["symbol"], item.get("dmc_code"),
                       item.get("anchor_code"))
            )
        except ModelError as exc:
            r.problem(path, str(exc))

    for i, item in enumerate(r.as_list(data["cells"], "$.cells")):
        path = f"$.cells[{i}]"
        if not r.obj(item, path, ("x", "y", "colour")):
            continue
        x, y = r.as_int(item["x"], f"{path}.x"), r.as_int(item["y"], f"{path}.y")
        colour = r.as_str(item["colour"], f"{path}.colour")
        if x is None or y is None or colour is None:
            continue
        if project.cell_at(x, y) is not None:
            r.problem(path, f"duplicate cell ({x}, {y})")
            continue
        try:
            project.set_cell(x, y, colour)
        except ModelError as exc:
            r.problem(path, str(exc))

    for i, item in enumerate(r.as_list(data["ornaments"], "$.ornaments")):
        path = f"$.ornaments[{i}]"
        if not r.obj(item, path, ("id", "kind", "colour", "p1", "p2")):
            continue
        kind = r.as_enum(OrnamentKind, item["kind"], f"{path}.kind")
        p1, p2 = r.as_hole(item["p1"], f"{path}.p1"), r.as_hole(item["p2"], f"{path}.p2")
        colour = r.as_str(item["colour"], f"{path}.colour")
        if kind is None or p1 is None or p2 is None or colour is None:
            continue
        try:
            project.add_ornament(Ornament(item["id"], kind, colour, p1, p2))
        except ModelError as exc:
            r.problem(path, str(exc))

    repeats = []
    for i, item in enumerate(r.as_list(data.get("repeats", []), "$.repeats")):
        path = f"$.repeats[{i}]"
        if not r.obj(item, path, _REPEAT_KEYS):
            continue
        axis = r.as_enum(RepeatAxis, item["axis"], f"{path}.axis")
        kind = r.as_enum(RepeatKind, item["kind"], f"{path}.kind")
        start, end = r.as_int(item["start"], f"{path}.start"), r.as_int(item["end"], f"{path}.end")
        band, extent = r.as_pair(item["band"], f"{path}.band"), r.as_pair(item["extent"], f"{path}.extent")
        if None in (axis, kind, start, end, band, extent):
            continue
        try:
            repeats.append(Repeat(axis, kind, start, end, band, extent))
        except ModelError as exc:
            r.problem(path, str(exc))
    try:
        project.repeats = repeats
    except ModelError as exc:
        r.problem("$.repeats", str(exc))

    stretches = []
    for i, item in enumerate(r.as_list(data.get("open_repeats", []), "$.open_repeats")):
        path = f"$.open_repeats[{i}]"
        later = version is not None and version >= 6
        if not later:
            if not r.obj(item, path, _OPEN_REPEAT_KEYS + ("copies",)):
                continue
        elif not r.obj(item, path, _OPEN_REPEAT_KEYS, ("copies",) + _OPEN_REPEAT_LATER):
            continue
        elif ("copies" in item) == ("length" in item):
            r.problem(path, "expected one of 'copies' and 'length'")
            continue
        axis = r.as_enum(RepeatAxis, item["axis"], f"{path}.axis")
        kind = r.as_enum(RepeatKind, item["kind"], f"{path}.kind")
        start, end = r.as_int(item["start"], f"{path}.start"), r.as_int(item["end"], f"{path}.end")
        copies = r.as_int(item["copies"], f"{path}.copies") if "copies" in item else None
        length = r.as_int(item["length"], f"{path}.length") if "length" in item else None
        band = r.as_pair(item["band"], f"{path}.band") if "band" in item else None
        extent = r.as_pair(item["extent"], f"{path}.extent") if "extent" in item else None
        align = r.as_enum(StretchAlign, item["align"], f"{path}.align") if "align" in item else StretchAlign.START
        given = [("copies", copies), ("length", length), ("band", band), ("extent", extent), ("align", align)]
        if None in (axis, kind, start, end, align) or any(v is None for k, v in given if k in item):
            continue
        try:
            stretches.append(Stretch(axis, kind, start, end, copies, band, extent, align, length))
        except ModelError as exc:
            r.problem(path, str(exc))
    try:
        project.stretches = stretches
    except ModelError as exc:
        r.problem("$.open_repeats", str(exc))

    regions = []
    for i, item in enumerate(r.as_list(data.get("regions", []), "$.regions")):
        path = f"$.regions[{i}]"
        if not r.obj(item, path, _REGION_KEYS):
            continue
        name = r.as_str(item["name"], f"{path}.name")
        cells = _read_runs(r, item["rows"], f"{path}.rows")
        if name is None or cells is None:
            continue
        try:
            regions.append(Region(name, frozenset(cells)))
        except ModelError as exc:
            r.problem(path, str(exc))
    if "regions" in data and not regions and not r.problems:
        r.problem("$.regions", "is written only for a project with regions; leave it out for none")
    try:
        project.regions = regions
    except ModelError as exc:
        r.problem("$.regions", str(exc))

    r.fail_if_problems()
    return project


def _read_runs(r: _Reader, value: Any, path: str) -> list[tuple[int, int]] | None:
    """A region's cells from runs ``[y, first x, last x]``, which must come row by row and left to right, each as
    long as it goes (the writer's layout)."""
    cells: list[tuple[int, int]] = []
    before: tuple[int, int] | None = None  # the last run's row and last x
    ok = True
    for j, run in enumerate(r.as_list(value, path)):
        where = f"{path}[{j}]"
        if not isinstance(run, list) or len(run) != 3:
            r.problem(where, f"expected [y, first x, last x], got {_describe(run)}")
            ok = False
            continue
        y, first, last = (r.as_int(v, f"{where}[{k}]") for k, v in enumerate(run))
        if y is None or first is None or last is None:
            ok = False
            continue
        if min(y, first) < 0 or first > last:
            r.problem(where, f"a run goes from a first x to a last x no smaller, from 0, not {run}")
            ok = False
            continue
        if before is not None and (y < before[0] or (y == before[0] and first <= before[1] + 1)):
            r.problem(where, "runs come row by row and left to right, apart and each as long as it goes")
            ok = False
            continue
        before = (y, last)
        cells += [(x, y) for x in range(first, last + 1)]
    return cells if ok else None


def _read_settings(r: _Reader, value: Any, path: str, version: int | None) -> RouteSettings:
    """Route settings: ``over_diagonal`` is required; the other fields take defaults if omitted.

    ``open_repeats`` is only known from schema version 5 (amendment 18)."""
    defaults = RouteSettings()
    later = () if version is None or version >= 5 else ("open_repeats",)
    optional = tuple(n for n in _SETTINGS_FIELDS if n != "over_diagonal" and n not in later)
    if not r.obj(value, path, ("over_diagonal",), optional):
        return defaults
    changes: dict[str, Any] = {}
    ok = True
    for name in _SETTINGS_FIELDS:
        if name not in value:
            continue
        raw = value[name]
        if name in _SETTINGS_ENUMS:
            parsed = r.as_enum(_SETTINGS_ENUMS[name], raw, f"{path}.{name}")
        elif name == "max_travel_length" and raw is None:
            changes[name] = None
            continue
        else:
            parsed = r.as_int(raw, f"{path}.{name}")
        if parsed is None:
            ok = False
            continue
        changes[name] = parsed
    if not ok:
        return defaults
    try:
        return defaults.replace(**changes)
    except ModelError as exc:
        objected = [n for n in changes if _settings_field_objection(defaults, n, changes[n])]
        r.problem(f"{path}.{objected[0]}" if len(objected) == 1 else path, str(exc))
        return defaults


def _settings_field_objection(defaults: RouteSettings, name: str, value: Any) -> bool:
    """Whether the model objects to ``name`` set to ``value`` alone."""
    try:
        defaults.replace(**{name: value})
    except ModelError:
        return True
    return False


# -- reading routes ---------------------------------------------------------

_ROUTE_TOP_KEYS = ("format", "schema_version", "summary", "symmetry", "threads", "steps", "diagnostics")
_SEGMENT_KEYS = ("type", "kind", "cell", "colour", "role", "p1", "p2", "orientation")
_MOVE_KEYS = ("type", "p1", "p2", "length", "diagonal", "cost", "path", "step_costs")
_BREAKDOWN_KEYS = ("step_cost", "diagonal_penalty", "long_jump_penalty", "empty_cell_penalty", "total")
_GENERATOR_KEYS = ("id", "kind", "vector", "axis", "orientation_sign", "preserves_all_colours", "colour_id")
_BAND_KEYS = (
    "band_id",
    "y_range",
    "x_range",
    "primitive_generators",
    "composite_translation",
    "motif_repeat_type",
    "route_copy_generators",
    "re_solve_generators",
    "self_symmetric_components",
)


def loads_route(text: str) -> Route:
    """The route in a route JSON document, or raise :class:`RouteFormatError`."""
    try:
        data = json.loads(text, object_pairs_hook=_reject_duplicate_keys, parse_constant=_reject_constant)
    except _DuplicateKeyError as exc:
        raise RouteFormatError([f"$: duplicate key {exc.args[0]!r}"]) from None
    except ValueError as exc:  # includes json.JSONDecodeError
        raise RouteFormatError([f"$: invalid JSON: {exc}"]) from None
    except RecursionError:
        raise RouteFormatError(["$: invalid JSON: nested too deeply"]) from None
    return route_from_dict(data)


def load_route(path: str | os.PathLike[str]) -> Route:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise RouteFormatError([f"$: the file is not UTF-8 text ({exc.reason} at byte {exc.start})"]) from None
    return loads_route(text)


def route_from_dict(data: Any) -> Route:
    """Build a route from a parsed route JSON document, or raise :class:`RouteFormatError`.

    The threads, steps, diagnostics and symmetry are read; the summary and the
    other derived fields are then checked by writing the route again.
    """
    r = _Reader(RouteFormatError)
    if not r.obj(data, "$", _ROUTE_TOP_KEYS):
        r.fail_if_problems()
    if data["format"] != ROUTE_FORMAT_ID:
        r.problem("$.format", f"expected {ROUTE_FORMAT_ID!r}, got {_describe(data['format'])}")
    version = r.as_int(data["schema_version"], "$.schema_version")
    if version is not None and version > ROUTE_SCHEMA_VERSION:
        r.problem(
            "$.schema_version",
            f"schema version {version} was written by a newer stitchroute;"
            " this build reads versions 3 and 4",
        )
    elif version == 1:
        r.problem(
            "$.schema_version",
            "schema version 1 lists no copied or re-solved block ids; route the project again to write version 3",
        )
    elif version == 2:
        r.problem(
            "$.schema_version",
            "schema version 2 gives no band column ranges; route the project again to write version 3",
        )
    elif version is not None and version not in READABLE_ROUTE_SCHEMA_VERSIONS:
        r.problem(
            "$.schema_version", f"unsupported schema version {version}; this build reads versions 3 and 4"
        )
    r.fail_if_problems()  # do not guess at the layout of another format or version

    threads = [_read_thread(r, item, f"$.threads[{i}]", version)
               for i, item in enumerate(r.as_list(data["threads"], "$.threads"))]
    diagnostics = [
        _read_diagnostic(r, item, f"$.diagnostics[{i}]")
        for i, item in enumerate(r.as_list(data["diagnostics"], "$.diagnostics"))
    ]
    symmetry = _read_route_symmetry(r, data["symmetry"], "$.symmetry")
    colour_change_cost = None
    if r.obj(data["summary"], "$.summary", tuple(route_to_dict(Route())["summary"])):
        colour_change_cost = r.as_int(data["summary"]["colour_change_cost"], "$.summary.colour_change_cost")
    r.fail_if_problems()
    steps = [
        _read_step(r, item, f"$.steps[{i}]", threads) for i, item in enumerate(r.as_list(data["steps"], "$.steps"))
    ]
    r.fail_if_problems()
    try:
        route = Route(tuple(threads), tuple(steps), tuple(diagnostics), colour_change_cost, symmetry)
    except ModelError as exc:
        raise RouteFormatError([f"$: {exc}"]) from None
    mismatch = _first_difference(route_to_dict(route), data, "$")
    if mismatch is not None:
        path, expected, found = mismatch
        raise RouteFormatError([f"{path}: expected {expected} for this route, got {found}"])
    return route


def _read_model(r: _Reader, path: str, build: Any) -> Any:
    """``build()``, or ``None`` after recording the model's objection."""
    try:
        return build()
    except ModelError as exc:
        r.problem(path, str(exc))
        return None


def _read_optional_hole(r: _Reader, value: Any, path: str) -> Hole | None:
    return None if value is None else r.as_hole(value, path)


def _read_thread(r: _Reader, value: Any, path: str, version: int | None = ROUTE_SCHEMA_VERSION) -> Thread | None:
    optional = ("region",) if version is not None and version >= 4 else ()
    if not r.obj(value, path, ("colour", "cost_breakdown", "items"), optional):
        return None
    colour = r.as_str(value["colour"], f"{path}.colour")
    region = r.as_str(value["region"], f"{path}.region") if "region" in value else None
    if "region" in value and region is None:
        return None
    breakdown = None
    if r.obj(value["cost_breakdown"], f"{path}.cost_breakdown", _BREAKDOWN_KEYS):
        parts = [r.as_int(value["cost_breakdown"][k], f"{path}.cost_breakdown.{k}") for k in _BREAKDOWN_KEYS[:4]]
        if None not in parts:
            breakdown = _read_model(r, f"{path}.cost_breakdown", lambda: CostBreakdown(*parts))
    items = [_read_item(r, item, f"{path}.items[{i}]") for i, item in enumerate(r.as_list(value["items"], f"{path}.items"))]
    if colour is None or breakdown is None or None in items:
        return None
    return _read_model(r, path, lambda: Thread(colour, tuple(items), breakdown, region))


def _read_item(r: _Reader, value: Any, path: str) -> Segment | BacksideMove | None:
    if not isinstance(value, dict) or value.get("type") not in ("segment", "backside_move"):
        r.problem(path, "expected an object with type 'segment' or 'backside_move'")
        return None
    if value["type"] == "segment":
        if not r.obj(value, path, _SEGMENT_KEYS):
            return None
        kind = r.as_enum(SegmentKind, value["kind"], f"{path}.kind")
        role = r.as_enum(SegmentRole, value["role"], f"{path}.role")
        colour = r.as_str(value["colour"], f"{path}.colour")
        p1, p2 = r.as_hole(value["p1"], f"{path}.p1"), r.as_hole(value["p2"], f"{path}.p2")
        cell = None
        if value["cell"] is not None:
            hole = r.as_hole(value["cell"], f"{path}.cell")
            cell = None if hole is None else (hole.x, hole.y)
        orientation = None if value["orientation"] is None else r.as_enum(Diagonal, value["orientation"], f"{path}.orientation")
        if None in (kind, role, colour, p1, p2) or (value["cell"] is not None and cell is None):
            return None
        if value["orientation"] is not None and orientation is None:
            return None
        return _read_model(r, path, lambda: Segment(kind, cell, colour, role, p1, p2, orientation))
    if not r.obj(value, path, _MOVE_KEYS):
        return None
    holes = [r.as_hole(h, f"{path}.path[{i}]") for i, h in enumerate(r.as_list(value["path"], f"{path}.path"))]
    costs = [r.as_int(c, f"{path}.step_costs[{i}]") for i, c in enumerate(r.as_list(value["step_costs"], f"{path}.step_costs"))]
    if None in holes or None in costs:
        return None
    return _read_model(r, path, lambda: BacksideMove(tuple(holes), tuple(costs)))


def _read_step(r: _Reader, value: Any, path: str, threads: list[Thread]) -> NeedleStep | None:
    if not r.obj(value, path, ("kind", "colour", "p1", "p2", "segment", "cost", "flags")):
        return None
    kind = r.as_enum(NeedleStepKind, value["kind"], f"{path}.kind")
    colour = None if value["colour"] is None else r.as_str(value["colour"], f"{path}.colour")
    p1 = _read_optional_hole(r, value["p1"], f"{path}.p1")
    p2 = _read_optional_hole(r, value["p2"], f"{path}.p2")
    cost = r.as_int(value["cost"], f"{path}.cost")
    flags = [r.as_enum(StepFlag, f, f"{path}.flags[{i}]") for i, f in enumerate(r.as_list(value["flags"], f"{path}.flags"))]
    segment = None
    ref = value["segment"]
    if ref is not None:
        if r.obj(ref, f"{path}.segment", ("thread", "item")):
            t, i = r.as_int(ref["thread"], f"{path}.segment.thread"), r.as_int(ref["item"], f"{path}.segment.item")
            if t is not None and i is not None:
                if 0 <= t < len(threads) and 0 <= i < len(threads[t].items) and isinstance(threads[t].items[i], Segment):
                    segment = threads[t].items[i]
                else:
                    r.problem(f"{path}.segment", f"names no segment: thread {t}, item {i}")
    if kind is None or cost is None or None in flags or (ref is not None and segment is None):
        return None
    if (value["colour"] is not None and colour is None) or (value["p1"] is not None and p1 is None):
        return None
    if value["p2"] is not None and p2 is None:
        return None
    return _read_model(r, path, lambda: NeedleStep(kind, colour, p1, p2, segment, cost, tuple(flags)))


def _read_diagnostic(r: _Reader, value: Any, path: str) -> Diagnostic | None:
    if not r.obj(value, path, ("severity", "code", "message")):
        return None
    severity = r.as_enum(Severity, value["severity"], f"{path}.severity")
    code, message = r.as_str(value["code"], f"{path}.code"), r.as_str(value["message"], f"{path}.message")
    if severity is None or code is None or message is None:
        return None
    return Diagnostic(severity, code, message)


def _read_int_list(r: _Reader, value: Any, path: str, length: int) -> tuple[int, ...] | None:
    items = r.as_list(value, path)
    if len(items) != length:
        r.problem(path, f"expected {length} integers, got {_describe(value)}")
        return None
    numbers = [r.as_int(v, f"{path}[{i}]") for i, v in enumerate(items)]
    return None if None in numbers else tuple(numbers)


def _read_generator(r: _Reader, value: Any, path: str) -> Generator | None:
    if not r.obj(value, path, _GENERATOR_KEYS):
        return None
    gid = r.as_str(value["id"], f"{path}.id")
    kind = r.as_enum(GeneratorKind, value["kind"], f"{path}.kind")
    vector = None if value["vector"] is None else _read_int_list(r, value["vector"], f"{path}.vector", 2)
    axis = None if value["axis"] is None else _read_int_list(r, value["axis"], f"{path}.axis", 3)
    sign = r.as_int(value["orientation_sign"], f"{path}.orientation_sign")
    preserves = r.as_bool(value["preserves_all_colours"], f"{path}.preserves_all_colours")
    colour = None if value["colour_id"] is None else r.as_str(value["colour_id"], f"{path}.colour_id")
    if None in (gid, kind, sign, preserves) or (value["vector"] is not None and vector is None):
        return None
    if (value["axis"] is not None and axis is None) or (value["colour_id"] is not None and colour is None):
        return None
    return _read_model(r, path, lambda: Generator(gid, kind, vector, axis, sign, preserves, colour))


def _read_generators(r: _Reader, value: Any, path: str) -> tuple[Generator, ...] | None:
    found = [_read_generator(r, g, f"{path}[{i}]") for i, g in enumerate(r.as_list(value, path))]
    return None if None in found else tuple(found)


def _read_strings(r: _Reader, value: Any, path: str) -> tuple[str, ...] | None:
    found = [r.as_str(v, f"{path}[{i}]") for i, v in enumerate(r.as_list(value, path))]
    return None if None in found else tuple(found)


def _read_band(r: _Reader, value: Any, path: str) -> BandSymmetry | None:
    if not r.obj(value, path, _BAND_KEYS):
        return None
    band_id = r.as_str(value["band_id"], f"{path}.band_id")
    y_range = _read_int_list(r, value["y_range"], f"{path}.y_range", 2)
    x_range = _read_int_list(r, value["x_range"], f"{path}.x_range", 2)
    primitive = _read_generators(r, value["primitive_generators"], f"{path}.primitive_generators")
    composite = None
    if value["composite_translation"] is not None:
        composite = _read_generator(r, value["composite_translation"], f"{path}.composite_translation")
    repeat = r.as_enum(MotifRepeatType, value["motif_repeat_type"], f"{path}.motif_repeat_type")
    copy = _read_generators(r, value["route_copy_generators"], f"{path}.route_copy_generators")
    resolve = _read_generators(r, value["re_solve_generators"], f"{path}.re_solve_generators")
    selfsym = _read_strings(r, value["self_symmetric_components"], f"{path}.self_symmetric_components")
    if None in (band_id, y_range, x_range, primitive, repeat, copy, resolve, selfsym):
        return None
    if value["composite_translation"] is not None and composite is None:
        return None
    return _read_model(
        r, path, lambda: BandSymmetry(band_id, y_range, x_range, primitive, composite, repeat, copy, resolve, selfsym)
    )


def _read_route_symmetry(r: _Reader, value: Any, path: str) -> RouteSymmetry | None:
    if value is None:
        return None
    keys = ("bands", "global_generators", "copied_blocks", "re_solved_blocks", "self_symmetric_components")
    if not r.obj(value, path, keys):
        return None
    bands = [_read_band(r, b, f"{path}.bands[{i}]") for i, b in enumerate(r.as_list(value["bands"], f"{path}.bands"))]
    global_generators = _read_generators(r, value["global_generators"], f"{path}.global_generators")
    copied = _read_strings(r, value["copied_blocks"], f"{path}.copied_blocks")
    re_solved = _read_strings(r, value["re_solved_blocks"], f"{path}.re_solved_blocks")
    _read_strings(r, value["self_symmetric_components"], f"{path}.self_symmetric_components")  # derived; checked later
    if None in bands or None in (global_generators, copied, re_solved):
        return None
    info = _read_model(r, path, lambda: SymmetryInfo(tuple(bands), global_generators))
    if info is None:
        return None
    return _read_model(r, path, lambda: RouteSymmetry(info, copied, re_solved))


def _first_difference(expected: Any, found: Any, path: str) -> tuple[str, str, str] | None:
    """The first place where ``found`` differs from ``expected``, with both values, or ``None``."""
    if isinstance(expected, dict) and isinstance(found, dict):
        for key in expected:
            if key in found:
                difference = _first_difference(expected[key], found[key], f"{path}.{key}")
                if difference is not None:
                    return difference
        return None
    if isinstance(expected, list) and isinstance(found, list):
        for i, (a, b) in enumerate(zip(expected, found)):
            difference = _first_difference(a, b, f"{path}[{i}]")
            if difference is not None:
                return difference
        if len(expected) != len(found):
            return (path, f"{len(expected)} entries", f"{len(found)}")
        return None
    if expected == found and type(expected) is type(found):
        return None
    return (path, _compact(expected), _compact(found))

