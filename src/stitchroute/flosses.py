"""Thread catalogues: each brand's floss numbers, names and colours, the conversions between brands, and the
order of a list: the nearest to a colour first, then favourites, then the rest.

Headless and standard library only. A catalogue is a CSV file packaged in ``stitchroute/data`` with the columns
``number,name,rgb``; lines starting with ``#`` say where the data came from (``dmc.csv``, ``anchor.csv``).
``dmc-anchor.csv`` pairs each DMC number with the Anchor number a conversion chart gives for it (``dmc,anchor``).

A stitcher keeps few threads at hand, so up to :data:`MAX_FAVOURITES` of them can be marked as favourites; lists
show them first, in the same order as the rest (by number or by name). Given a colour, a list shows the
:data:`NEAREST` flosses nearest to it by CIEDE2000 before everything else.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import Enum
from functools import cache
from importlib.resources import files

from stitchroute.colour_match import difference
from stitchroute.core.errors import ModelError

#: The most threads that can be favourites.
MAX_FAVOURITES = 32
#: How many flosses nearest to a colour come first in a list.
NEAREST = 4
#: The conversion table: DMC numbers and the Anchor number a chart gives for each.
CONVERSIONS_FILE = "dmc-anchor.csv"

_RGB = re.compile(r"#[0-9a-f]{6}")
_PARTS = re.compile(r"(\d+)")


class Brand(Enum):
    DMC = "DMC"
    ANCHOR = "Anchor"

    @property
    def data_file(self) -> str:
        return f"{self.value.lower()}.csv"


class Order(Enum):
    """How a floss list is sorted."""

    NUMBER = "number"
    NAME = "name"

    @property
    def label(self) -> str:
        return {"number": "Number", "name": "Name"}[self.value]


@dataclass(frozen=True, slots=True)
class Floss:
    """One thread colour of a brand: its number (a code such as ``310``, ``B5200`` or ``ECRU``), name and colour."""

    brand: Brand
    number: str
    name: str
    rgb: str

    @property
    def key(self) -> str:
        """``"DMC 310"``: the brand and number, as favourites are stored."""
        return f"{self.brand.value} {self.number}"


def number_key(number: str) -> tuple:
    """Thread numbers in shade-card order: codes with letters first (``B5200``, ``Blanc``, ``Ecru``, ``White``),
    alphabetically with numbers in them by value, then plain numbers by value (``1`` ... ``3895``)."""
    text = number.strip().upper()
    if text.isdigit():
        return (1, int(text), text)
    parts = tuple(int(p) if p.isdigit() else p for p in _PARTS.split(text))
    return (0, parts, text)


def name_key(floss: Floss) -> tuple:
    return (floss.name.casefold(), number_key(floss.number))


def parse_catalogue(brand: Brand, text: str, source: str = "catalogue") -> tuple[Floss, ...]:
    """The flosses of a catalogue file's text, in number order; raises :class:`ModelError` naming the line."""
    flosses: dict[str, Floss] = {}
    header = None
    for number_of_line, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        row = next(csv.reader([line]))
        where = f"{source}, line {number_of_line}"
        if header is None:
            header = row
            if header != ["number", "name", "rgb"]:
                raise ModelError(f"{where}: the first row must be number,name,rgb, got {','.join(row)}")
            continue
        if len(row) != 3:
            raise ModelError(f"{where}: expected 3 fields, got {len(row)}")
        number, name, rgb = (field.strip() for field in row)
        rgb = rgb.lower()
        if not number or not name:
            raise ModelError(f"{where}: a floss needs a number and a name")
        if not _RGB.fullmatch(rgb):
            raise ModelError(f"{where}: colour {rgb!r} must look like #rrggbb")
        if number.upper() in flosses:
            raise ModelError(f"{where}: number {number} is listed twice")
        flosses[number.upper()] = Floss(brand, number, name, rgb)
    if header is None:
        raise ModelError(f"{source}: no number,name,rgb header")
    return tuple(sorted(flosses.values(), key=lambda f: number_key(f.number)))


@cache
def catalogue(brand: Brand = Brand.DMC) -> tuple[Floss, ...]:
    """The packaged catalogue of ``brand``, in number order."""
    data = files("stitchroute") / "data" / brand.data_file
    return parse_catalogue(brand, data.read_text(encoding="utf-8"), f"stitchroute/data/{brand.data_file}")


def parse_conversions(text: str, source: str = "conversions") -> tuple[tuple[str, str], ...]:
    """``(dmc, anchor)`` number pairs of a conversion file's text, in file order; raises :class:`ModelError`
    naming the line for a number neither catalogue has, a pair listed twice or a malformed row."""
    pairs: list[tuple[str, str]] = []
    header = None
    for number_of_line, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        row = [field.strip() for field in next(csv.reader([line]))]
        where = f"{source}, line {number_of_line}"
        if header is None:
            header = row
            if header != ["dmc", "anchor"]:
                raise ModelError(f"{where}: the first row must be dmc,anchor, got {','.join(row)}")
            continue
        if len(row) != 2 or not all(row):
            raise ModelError(f"{where}: expected a DMC number and an Anchor number")
        dmc, anchor = find(row[0], Brand.DMC), find(row[1], Brand.ANCHOR)
        if dmc is None or anchor is None:
            missing = f"DMC {row[0]}" if dmc is None else f"Anchor {row[1]}"
            raise ModelError(f"{where}: {missing} is not in the catalogue")
        if (dmc.number, anchor.number) in pairs:
            raise ModelError(f"{where}: DMC {dmc.number} and Anchor {anchor.number} are paired twice")
        pairs.append((dmc.number, anchor.number))
    if header is None:
        raise ModelError(f"{source}: no dmc,anchor header")
    return tuple(pairs)


@cache
def conversions() -> tuple[tuple[str, str], ...]:
    """The packaged ``(dmc, anchor)`` number pairs."""
    data = files("stitchroute") / "data" / CONVERSIONS_FILE
    return parse_conversions(data.read_text(encoding="utf-8"), f"stitchroute/data/{CONVERSIONS_FILE}")


def equivalents(floss: Floss) -> tuple[Floss, ...]:
    """The other brand's flosses the conversion table pairs with ``floss``, nearest in colour first."""
    if floss.brand is Brand.DMC:
        found = [find(anchor, Brand.ANCHOR) for dmc, anchor in conversions() if dmc == floss.number]
    else:
        found = [find(dmc, Brand.DMC) for dmc, anchor in conversions() if anchor == floss.number]
    return tuple(sorted((f for f in found if f is not None),
                        key=lambda f: (difference(floss.rgb, f.rgb), number_key(f.number))))


@cache
def _by_number(brand: Brand) -> dict[str, Floss]:
    return {f.number.upper(): f for f in catalogue(brand)}


def find(number: str | None, brand: Brand = Brand.DMC) -> Floss | None:
    """The floss with this number (letters in any case), if the catalogue has it."""
    if not number:
        return None
    return _by_number(brand).get(number.strip().upper())


def matches(floss: Floss, text: str) -> bool:
    """Whether a search for ``text`` finds the floss: its number starts with it, or its name contains it."""
    text = text.strip().casefold()
    return not text or floss.number.casefold().startswith(text) or text in floss.name.casefold()


class FavouritesFull(ValueError):
    """Raised when a floss is made a favourite while there are :data:`MAX_FAVOURITES` already."""


class Favourites:
    """The flosses a stitcher keeps at hand, by key, in the order they were added; at most ``limit``."""

    def __init__(self, keys: Iterable[str] = (), limit: int = MAX_FAVOURITES) -> None:
        self.limit = limit
        self._keys: list[str] = []
        for key in keys:
            if key not in self._keys and len(self._keys) < limit:
                self._keys.append(key)

    def __contains__(self, floss: Floss | str) -> bool:
        return (floss.key if isinstance(floss, Floss) else floss) in self._keys

    def __len__(self) -> int:
        return len(self._keys)

    def __iter__(self) -> Iterator[str]:
        return iter(self._keys)

    @property
    def full(self) -> bool:
        return len(self._keys) >= self.limit

    def add(self, floss: Floss) -> None:
        if floss.key in self._keys:
            return
        if self.full:
            raise FavouritesFull(
                f"there are {self.limit} favourites already: take one off before adding {floss.key}"
            )
        self._keys.append(floss.key)

    def remove(self, floss: Floss) -> None:
        if floss.key in self._keys:
            self._keys.remove(floss.key)

    def toggle(self, floss: Floss) -> bool:
        """Make the floss a favourite, or no longer one; whether it is one now. Raises :class:`FavouritesFull`."""
        if floss in self:
            self.remove(floss)
            return False
        self.add(floss)
        return True


def nearest(flosses: Iterable[Floss], rgb: str, count: int = NEAREST) -> list[tuple[Floss, float]]:
    """The ``count`` flosses nearest to the colour ``rgb`` by CIEDE2000, with their differences, nearest first
    (equal differences by number)."""
    scored = [(f, difference(rgb, f.rgb)) for f in flosses]
    return sorted(scored, key=lambda pair: (pair[1], number_key(pair[0].number)))[:count]


def ordered(flosses: Iterable[Floss], order: Order = Order.NUMBER, favourites: Iterable[str] = (),
            search: str = "", near: str | None = None) -> list[Floss]:
    """The flosses a search finds: with a colour ``near``, the :data:`NEAREST` nearest to it first; then the
    favourites; then the rest. The favourites and the rest are each sorted by number or by name."""
    keep = set(favourites)
    key = (lambda f: number_key(f.number)) if order is Order.NUMBER else name_key
    found = [f for f in flosses if matches(f, search)]
    first = [f for f, _ in nearest(found, near)] if near else []
    rest = sorted((f for f in found if f not in first), key=lambda f: (f.key not in keep, key(f)))
    return first + rest


__all__ = [
    "CONVERSIONS_FILE",
    "MAX_FAVOURITES",
    "NEAREST",
    "Brand",
    "Favourites",
    "FavouritesFull",
    "Floss",
    "Order",
    "catalogue",
    "conversions",
    "equivalents",
    "find",
    "matches",
    "name_key",
    "nearest",
    "number_key",
    "ordered",
    "parse_catalogue",
    "parse_conversions",
]
