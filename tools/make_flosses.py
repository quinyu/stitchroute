"""Make a packaged floss catalogue from a brand's colour chart page, saved as HTML (amendment 15).

    python tools/make_flosses.py dmc PAGE.html --read-on 2026-12-22

The page is read, never run: the standard library's HTML parser takes the colour table's rows (a swatch whose
style gives the colour, then the number, then the name, then anything else) and the result is written to
``src/stitchroute/data/<brand>.csv`` as ``number,name,rgb``, after comment lines saying where it came from.

For DMC the page is https://lordlibidan.com/dmc-color-chart/ ("DMC floss colors by number, with commonly used
(unofficial) names"). A note in brackets keeps its first part and drops a pointer to further reading ("disputed,
see did DMC 868 ever exist?" becomes "disputed"). The page's names and colours are then corrected where they do not
fit the thread (``CORRECTIONS``): names that differ in meaning from DMC's own, as other published DMC lists give
them, and one colour.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SOURCES = {
    "dmc": (
        "https://lordlibidan.com/dmc-color-chart/",
        "DMC floss colours by number, with commonly used (unofficial) names and screen colours",
    ),
}
# Corrections to the page, checked on 2026-12-24 against four other published DMC lists (Beth-Allan's
# cross-stitch-tracker, Cross-Canvas-Art-Studio's floss_dmc.json, yomimono's stitchcraft and x4nemi's thread-index):
# number -> (name, rgb), None keeping the page's. Each name is DMC's own as at least three of them give it (777: two),
# where the page's differs in meaning, often not fitting the colour (152 "Tawny – Dark" is a light pink). 3766 is as
# dark as 807 Peacock Blue on the page; three of the lists give #99cfd9.
CORRECTIONS = {
    "dmc": {
        "150": ("Dusty Rose – Ultra Very Dark", None),
        "151": ("Dusty Rose – Very Light", None),
        "152": ("Shell Pink – Medium Light", None),
        "153": ("Violet – Very Light", None),
        "154": ("Grape – Very Dark", None),
        "155": ("Blue Violet – Medium Dark", None),
        "156": ("Blue Violet – Medium Light", None),
        "157": ("Cornflower Blue – Very Light", None),
        "158": ("Cornflower Blue – Medium Very Dark", None),
        "159": ("Gray Blue – Light", None),
        "160": ("Gray Blue – Medium", None),
        "161": ("Gray Blue", None),
        "162": ("Blue – Ultra Very Light", None),
        "163": ("Celadon Green – Medium", None),
        "164": ("Forest Green – Light", None),
        "165": ("Moss Green – Very Light", None),
        "166": ("Moss Green – Medium Light", None),
        "167": ("Yellow Beige – Very Dark", None),
        "168": ("Pewter – Very Light", None),
        "169": ("Pewter – Light", None),
        "311": ("Navy Blue – Medium", None),
        "322": ("Baby Blue – Dark", None),
        "327": ("Violet – Dark", None),
        "336": ("Navy Blue", None),
        "402": ("Mahogany – Very Light", None),
        "505": ("Jade Green", None),
        "603": ("Cranberry", None),
        "642": ("Beige Gray – Dark", None),
        "644": ("Beige Gray – Medium", None),
        "725": ("Topaz – Medium Light", None),
        "728": ("Topaz", None),
        "777": ("Raspberry – Very Dark", None),
        "779": ("Cocoa – Dark", None),
        "803": ("Baby Blue – Ultra Very Dark", None),
        "823": ("Navy Blue – Dark", None),
        "939": ("Navy Blue – Very Dark", None),
        "967": ("Apricot – Very Light", None),
        "3756": ("Baby Blue – Ultra Very Light", None),
        "3766": (None, "#99cfd9"),
        "3771": ("Terra Cotta – Ultra Very Light", None),
    },
}
NOTES = {
    "dmc": (
        "# 39 names that differ in meaning from DMC's own are replaced by DMC's (150 \"Red – Bright\" is Dusty\n"
        "# Rose – Ultra Very Dark), and 3766, as dark as 807 on the page, is #99cfd9: see CORRECTIONS in\n"
        "# tools/make_flosses.py.\n"
    ),
}
DATA = Path(__file__).resolve().parent.parent / "src" / "stitchroute" / "data"
_BACKGROUND = re.compile(r"background(?:-color)?\s*:\s*(#[0-9A-Fa-f]{6})")
_SEE = re.compile(r",\s*see\b[^)]*\)")


class ChartTable(HTMLParser):
    """The rows of the page's tables: each cell's text and the colour of any swatch in it."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[dict]] = []
        self._row: list[dict] | None = None
        self._cell: dict | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = {"tag": tag, "text": "", "rgb": None}
        elif self._cell is not None:
            match = _BACKGROUND.search(dict(attrs).get("style") or "")
            if match:
                self._cell["rgb"] = match.group(1).lower()

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(self._cell)
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell["text"] += data


def flosses(html: str) -> list[tuple[str, str, str]]:
    """``(number, name, rgb)`` for each row of the chart, in the page's order; raises ``ValueError`` on a row that
    does not read as one."""
    table = ChartTable()
    table.feed(html)
    found: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for row in table.rows:
        if not row or row[0]["tag"] != "td":
            continue  # a header row
        if len(row) < 3 or row[0]["rgb"] is None:
            raise ValueError(f"a row that is not swatch, number, name: {[c['text'].strip() for c in row]}")
        number = " ".join(row[1]["text"].split())
        name = _SEE.sub(")", " ".join(row[2]["text"].split()))
        if not number or not name:
            raise ValueError(f"a row with no number or name: {number!r} {name!r}")
        if number.upper() in seen:
            raise ValueError(f"number {number} is listed twice")
        seen.add(number.upper())
        found.append((number, name, row[0]["rgb"]))
    if not found:
        raise ValueError("no colour table on the page")
    return found


def corrected(rows: list[tuple[str, str, str]], corrections: dict[str, tuple[str | None, str | None]]
              ) -> list[tuple[str, str, str]]:
    """The rows with each correction's name and colour in place of the page's; raises ``ValueError`` if a corrected
    number is not on the page or a correction changes nothing (the page has been put right)."""
    left = dict(corrections)
    out = []
    for number, name, rgb in rows:
        if number in left:
            new_name, new_rgb = left.pop(number)
            if (new_name or name, new_rgb or rgb) == (name, rgb):
                raise ValueError(f"the correction to {number} changes nothing: the page has it so already")
            name, rgb = new_name or name, new_rgb or rgb
        out.append((number, name, rgb))
    if left:
        raise ValueError(f"corrected numbers not on the page: {', '.join(sorted(left))}")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("brand", choices=sorted(SOURCES))
    parser.add_argument("page", type=Path, help="the chart page, saved as HTML")
    parser.add_argument("--read-on", required=True, help="the date the page was read, as YYYY-MM-DD")
    parser.add_argument("--out", type=Path, help="where to write (default: src/stitchroute/data/<brand>.csv)")
    args = parser.parse_args(argv)
    url, what = SOURCES[args.brand]
    try:
        rows = corrected(flosses(args.page.read_text(encoding="utf-8")), CORRECTIONS.get(args.brand, {}))
    except (OSError, ValueError) as exc:
        print(f"make_flosses: {exc}", file=sys.stderr)
        return 1
    out = args.out or DATA / f"{args.brand}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as file:
        file.write(f"# {what}.\n# From {url}, read on {args.read_on}; made by tools/make_flosses.py.\n")
        file.write(NOTES.get(args.brand, ""))
        file.write("# Screen colours are approximate: a thread's colour on fabric differs.\n")
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["number", "name", "rgb"])
        writer.writerows(rows)
    print(f"{out}: {len(rows)} flosses")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
