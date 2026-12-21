"""JSON save and load for projects (format ``stitchroute.project``, schema version 2).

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
"""

from __future__ import annotations

import dataclasses
import json
import os
from enum import Enum
from pathlib import Path
from typing import Any

from .errors import ModelError, ProjectFormatError
from .geometry import Diagonal, Hole
from .model import Colour, Ornament, OrnamentKind, Project, RouteSettings, RoutingMode

FORMAT_ID = "stitchroute.project"
SCHEMA_VERSION = 2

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
_SETTINGS_FIELDS = tuple(f.name for f in dataclasses.fields(RouteSettings))
_SETTINGS_ENUMS: dict[str, type[Enum]] = {"over_diagonal": Diagonal, "routing_mode": RoutingMode}


# -- writing --------------------------------------------------------------


def project_to_dict(project: Project) -> dict[str, Any]:
    settings = project.route_settings
    settings_doc: dict[str, Any] = {}
    for name in _SETTINGS_FIELDS:
        value = getattr(settings, name)
        settings_doc[name] = value.value if isinstance(value, Enum) else value
    return {
        "format": FORMAT_ID,
        "schema_version": SCHEMA_VERSION,
        "name": project.name,
        "width": project.width,
        "height": project.height,
        "fabric_count": project.fabric_count,
        "colours": [
            {"id": c.id, "name": c.name, "rgb": c.rgb, "symbol": c.symbol, "dmc_code": c.dmc_code}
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
    }


def dumps(project: Project) -> str:
    """The project as JSON text, ending in a newline."""
    return _format(project_to_dict(project), 0) + "\n"


def save(project: Project, path: str | os.PathLike[str]) -> None:
    """Write the project to ``path``, replacing the file only once the new text is fully written."""
    target = Path(path)
    temporary = target.with_name(target.name + ".tmp")
    with open(temporary, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(dumps(project))
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, target)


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
    return project_from_dict(data)


def load(path: str | os.PathLike[str]) -> Project:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ProjectFormatError([f"$: the file is not UTF-8 text ({exc.reason} at byte {exc.start})"]) from None
    return loads(text)


class _Reader:
    """Collects problems, each tagged with a JSON path."""

    def __init__(self) -> None:
        self.problems: list[str] = []

    def problem(self, path: str, message: str) -> None:
        self.problems.append(f"{path}: {message}")

    def fail_if_problems(self) -> None:
        if self.problems:
            raise ProjectFormatError(self.problems)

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

    def as_list(self, value: Any, path: str) -> list[Any]:
        if not isinstance(value, list):
            self.problem(path, f"expected an array, got {_describe(value)}")
            return []
        return value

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
    if not r.obj(data, "$", _TOP_KEYS):
        r.fail_if_problems()
    if data["format"] != FORMAT_ID:
        r.problem("$.format", f"expected {FORMAT_ID!r}, got {_describe(data['format'])}")
    version = r.as_int(data["schema_version"], "$.schema_version")
    if version is not None and version > SCHEMA_VERSION:
        r.problem(
            "$.schema_version",
            f"schema version {version} was written by a newer stitchroute; this build reads version {SCHEMA_VERSION}",
        )
    elif version is not None and version != SCHEMA_VERSION:
        r.problem("$.schema_version", f"unsupported schema version {version}; this build reads version {SCHEMA_VERSION}")
    r.fail_if_problems()  # do not guess at the layout of another format or version

    name = r.as_str(data["name"], "$.name")
    width = r.as_int(data["width"], "$.width")
    height = r.as_int(data["height"], "$.height")
    fabric_count = r.as_int(data["fabric_count"], "$.fabric_count")
    settings = _read_settings(r, data["route_settings"], "$.route_settings")
    if data["symmetry"] is not None:
        r.problem("$.symmetry", "is reserved and must be null: symmetry is derived from the pattern, not stored")
    if width is None or height is None:
        r.fail_if_problems()
    try:
        project = Project(
            width,
            height,
            name=name if name is not None else "",
            fabric_count=fabric_count if fabric_count is not None else 14,
            route_settings=settings,
        )
    except ModelError as exc:
        raise ProjectFormatError([*r.problems, f"$: {exc}"]) from None

    for i, item in enumerate(r.as_list(data["colours"], "$.colours")):
        path = f"$.colours[{i}]"
        if not r.obj(item, path, ("id", "name", "rgb", "symbol"), ("dmc_code",)):
            continue
        try:
            project.add_colour(Colour(item["id"], item["name"], item["rgb"], item["symbol"], item.get("dmc_code")))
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

    r.fail_if_problems()
    return project


def _read_settings(r: _Reader, value: Any, path: str) -> RouteSettings:
    """Route settings: ``over_diagonal`` is required; the other fields take defaults if omitted."""
    defaults = RouteSettings()
    optional = tuple(n for n in _SETTINGS_FIELDS if n != "over_diagonal")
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
        r.problem(path, str(exc))
        return defaults
