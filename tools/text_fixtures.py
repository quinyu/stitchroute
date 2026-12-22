"""Text-grid fixtures: the text grid is the source of truth, the project JSON is generated from it.

A grid is rows of equal width: ``.`` for plain fabric and one character per
palette colour for a full cross. The JSON is written by the repository's
serializer, never by hand. Each fixture has a small script in this folder
(``make_<name>.py``) that declares it and regenerates its JSON.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from stitchroute.core.model import Colour, Project, RepeatAxis, RepeatKind, RouteSettings, Stretch  # noqa: E402
from stitchroute.core.serialization import dumps  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
FABRIC = "."
#: Fabric count of every text fixture, in stitches per inch.
FABRIC_COUNT = 14


def _and_list(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


@dataclass(frozen=True, eq=False)
class TextFixture:
    """One fixture: its name, grid size, palette (in palette order) and grid character of each colour."""

    name: str
    rows: int
    columns: int
    palette: tuple[Colour, ...]
    colour_of: Mapping[str, str]  # grid character -> colour id
    #: Open repeats (amendment 17), kept with the project.
    stretches: tuple[Stretch, ...] = ()

    @property
    def text_path(self) -> Path:
        return FIXTURES / f"{self.name}.txt"

    @property
    def json_path(self) -> Path:
        return FIXTURES / f"{self.name}.json"

    @property
    def alphabet(self) -> list[str]:
        return [FABRIC, *sorted(self.colour_of)]

    def parse(self, text: str) -> list[str]:
        """The rows of the grid, checked: size and alphabet (one final newline allowed)."""
        lines = text.split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        if len(lines) != self.rows:
            raise ValueError(f"{self.name}: {len(lines)} rows, expected {self.rows}")
        allowed = set(self.alphabet)
        for y, line in enumerate(lines, start=1):
            if len(line) != self.columns:
                raise ValueError(f"{self.name}: row {y} has {len(line)} characters, expected {self.columns}")
            unknown = sorted(set(line) - allowed)
            if unknown:
                raise ValueError(
                    f"{self.name}: row {y} has {', '.join(map(repr, unknown))};"
                    f" only {_and_list([repr(c) for c in self.alphabet])} are allowed"
                )
        return lines

    def build(self, rows: list[str]) -> Project:
        """The project for the rows: default route settings, no ornaments, the fixture's open repeats."""
        project = Project(
            self.columns,
            self.rows,
            name=self.name,
            fabric_count=FABRIC_COUNT,
            colours=self.palette,
            route_settings=RouteSettings(),
        )
        for y, row in enumerate(rows):
            for x, char in enumerate(row):
                if char != FABRIC:
                    project.set_cell(x, y, self.colour_of[char])
        project.stretches = self.stretches
        return project

    def grid_of(self, project: Project) -> list[str]:
        """The rows a project's full crosses make, the inverse of :meth:`build`."""
        char_of = {colour: char for char, colour in self.colour_of.items()}
        rows = [[FABRIC] * project.width for _ in range(project.height)]
        for cell in project.cells:
            rows[cell.y][cell.x] = char_of[cell.colour_id]
        return ["".join(row) for row in rows]

    def generate(self) -> str:
        """The JSON text for the fixture, from its text grid."""
        return dumps(self.build(self.parse(self.text_path.read_text(encoding="utf-8"))))

    def main(self, argv: list[str]) -> int:
        """Write the JSON; with ``--check``, exit 1 instead if the committed JSON is stale."""
        text = self.generate()
        relative = self.json_path.relative_to(ROOT)
        if "--check" in argv:
            current = self.json_path.read_text(encoding="utf-8") if self.json_path.exists() else None
            if current != text:
                print(f"{relative} is stale: run python tools/make_{self.name}.py", file=sys.stderr)
                return 1
            return 0
        self.json_path.write_text(text, encoding="utf-8")
        print(f"wrote {relative}")
        return 0


__all__ = ["FABRIC", "FABRIC_COUNT", "FIXTURES", "ROOT", "Colour", "RepeatAxis", "RepeatKind", "Stretch", "TextFixture"]
