"""Picking a palette colour from the DMC or Anchor list: favourites first, and the nearest four to a colour
typed or dialled in before them (amendment 15).

Driven with pytest-qt on the offscreen platform; skipped when PySide6 or pytest-qt is not installed. The conftest
keeps the favourites in a temporary settings folder.
"""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pytestqt")

from PySide6.QtCore import Qt  # noqa: E402
from support import RED  # noqa: E402

from stitchroute.core.model import Colour, Project  # noqa: E402
from stitchroute.flosses import (  # noqa: E402
    MAX_FAVOURITES,
    Brand,
    Favourites,
    Order,
    catalogue,
    conversions,
    find,
    nearest,
)
from stitchroute.gui.dialogs import ColourDialog  # noqa: E402
from stitchroute.gui.floss_picker import DISTANCE_COLUMN, NO_STAR, OTHER_COLUMN, STAR, FlossPicker  # noqa: E402
from stitchroute.gui.settings import load_favourites, save_favourites  # noqa: E402


@pytest.fixture
def picker(qtbot):
    widget = FlossPicker(catalogue(Brand.DMC))
    qtbot.addWidget(widget)
    widget.resize(500, 600)
    widget.show()
    return widget


def shown(picker, column=1, rows=None):
    model = picker.model
    return [model.data(model.index(r, column)) for r in range(rows or model.rowCount())]


def click_star(qtbot, picker, row):
    rect = picker.table.visualRect(picker.model.index(row, 0))
    qtbot.mouseClick(picker.table.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())


def test_the_list_searches_and_sorts(picker):
    assert picker.model.rowCount() == 501 and shown(picker, rows=5) == ["B5200", "Blanc", "Ecru", "White", "1"]
    picker.search.setText("31")
    assert shown(picker)[:4] == ["31", "310", "311", "312"]
    picker.search.setText("garnet")
    assert set(shown(picker, 2)) == {f.name for f in catalogue() if "garnet" in f.name.lower()}
    picker.search.clear()
    picker.set_order(Order.NAME)
    names = shown(picker, 2)
    assert names == sorted(names, key=str.casefold) and len(names) == 501
    assert shown(picker, 0, 3) == [NO_STAR] * 3


def test_a_star_makes_a_favourite_shown_first_and_kept(picker, qtbot):
    picker.search.setText("321")
    assert shown(picker) == ["321"]
    click_star(qtbot, picker, 0)
    assert "DMC 321" in picker.favourites and list(load_favourites()) == ["DMC 321"]
    picker.search.clear()
    assert shown(picker, rows=2) == ["321", "B5200"] and shown(picker, 0, 2) == [STAR, NO_STAR]
    picker.set_order(Order.NAME)
    assert shown(picker, rows=1) == ["321"]  # first in either order
    assert "Favourites: 1 of 32" in picker.count.text()
    picker.select(find("321"))
    assert picker.favourite_button.text().endswith("Take off favourites")
    qtbot.mouseClick(picker.favourite_button, Qt.MouseButton.LeftButton)
    assert len(load_favourites()) == 0 and shown(picker, 0, 1) == [NO_STAR]


def test_no_more_than_32_favourites(qtbot):
    keys = [f.key for f in catalogue()[4:4 + MAX_FAVOURITES]]
    save_favourites(Favourites(keys))
    picker = FlossPicker(catalogue())
    qtbot.addWidget(picker)
    assert len(picker.favourites) == 32 and shown(picker, rows=32) == [k.split()[1] for k in keys]
    picker.search.setText("310")
    picker.select(find("310"))
    assert not picker.favourite_button.isEnabled()
    click_star(qtbot, picker, 0)
    assert "DMC 310" not in picker.favourites and "32 favourites already" in picker.count.text()
    assert len(load_favourites()) == 32


def test_picking_a_floss_fills_in_the_colour(qtbot):
    project = Project(4, 4, colours=[RED])
    dialog = ColourDialog(project)
    qtbot.addWidget(dialog)
    dialog.picker.search.setText("321")
    dialog.picker.table.setCurrentIndex(dialog.picker.model.index(0, 1))
    assert (dialog.name.text(), dialog.rgb, dialog.dmc.text(), dialog.anchor.text()) == ("Red", "#bd1136", "321", "47")
    assert dialog.colour() == Colour("red-2", "Red", "#bd1136", dialog.symbol.currentData(), "321", "47")
    dialog.picker.search.setText("666")
    dialog.picker.table.setCurrentIndex(dialog.picker.model.index(0, 1))
    assert dialog.name.text() == find("666").name  # still the name a floss gave: it follows
    dialog.name.setText("Cherry")
    dialog.picker.search.setText("817")
    dialog.picker.table.setCurrentIndex(dialog.picker.model.index(0, 1))
    assert (dialog.name.text(), dialog.dmc.text(), dialog.rgb) == ("Cherry", "817", find("817").rgb)


def test_editing_a_colour_starts_at_its_floss(qtbot):
    black = Colour("black", "Black", "#1a1a1a", "circle", "310")
    project = Project(4, 4, colours=[black])
    dialog = ColourDialog(project, black)
    qtbot.addWidget(dialog)
    assert dialog.picker.current() == find("310") and dialog.rgb == "#1a1a1a"  # nothing changed by opening it
    dialog.dmc.setText("")
    qtbot.keyClicks(dialog.dmc, "ecru")  # a number typed in moves the list, and changes nothing else
    assert dialog.picker.current() == find("Ecru") and dialog.rgb == "#1a1a1a" and dialog.name.text() == "Black"
    dialog.picker.search.setText("413")
    dialog.picker.table.setCurrentIndex(dialog.picker.model.index(0, 1))
    assert dialog.name.text() == find("413").name and dialog.colour().id == "black"


def pick_row(dialog, row):
    dialog.picker.table.setCurrentIndex(dialog.picker.model.index(row, 1))


def test_a_colour_typed_in_the_search_puts_the_nearest_four_first(picker):
    assert picker.table.isColumnHidden(DISTANCE_COLUMN)
    for text in ("#bd1136", "189 17 54", "rgb(189, 17, 54)"):
        picker.search.setText(text)
        assert shown(picker, rows=4) == [f.number for f, _ in nearest(catalogue(), "#bd1136")]
        assert shown(picker, rows=1) == ["321"] and shown(picker, DISTANCE_COLUMN, 2)[0] == "0.0"
        assert picker.model.rowCount() == 501 and shown(picker, DISTANCE_COLUMN)[4] == ""  # the rest follow
    assert not picker.table.isColumnHidden(DISTANCE_COLUMN) and "Nearest to #bd1136 first" in picker.count.text()
    picker.search.setText("hsv 0 0 0")
    assert shown(picker, rows=1) == ["310"]
    picker.search.setText("red")  # a name, not a colour: no ΔE column
    assert picker.table.isColumnHidden(DISTANCE_COLUMN) and picker.model.target is None


def test_both_brands_and_their_equivalents(qtbot):
    dialog = ColourDialog(Project(4, 4, colours=[RED]))
    qtbot.addWidget(dialog)
    picker = dialog.picker
    assert picker.brand_box.count() == 2 and picker.brand is Brand.DMC
    assert picker.model.headerData(OTHER_COLUMN, Qt.Orientation.Horizontal) == "≈ Anchor"
    picker.search.setText("310")
    assert shown(picker, OTHER_COLUMN, 1) == ["403"]
    picker.set_brand(Brand.ANCHOR)
    assert picker.search.text() == "310" and shown(picker, 2) == ["Topaz Vy Dk"]  # the search stays: Anchor 310
    picker.search.clear()
    assert picker.model.rowCount() == 444
    picker.search.setText("403")
    assert shown(picker, rows=1) == ["403"] and shown(picker, OTHER_COLUMN, 1) == ["310"]
    assert picker.model.headerData(OTHER_COLUMN, Qt.Orientation.Horizontal) == "≈ DMC"
    picker.select(find("321"))  # a DMC floss: the list turns to DMC
    assert picker.brand is Brand.DMC and picker.current() == find("321")


def test_an_anchor_floss_gives_its_dmc_equivalent(qtbot):
    dialog = ColourDialog(Project(4, 4, colours=[RED]))
    qtbot.addWidget(dialog)
    dialog.picker.set_brand(Brand.ANCHOR)
    dialog.picker.search.setText("403")
    pick_row(dialog, 0)
    black = find("403", Brand.ANCHOR)
    assert (dialog.name.text(), dialog.rgb, dialog.dmc.text(), dialog.anchor.text()) == ("Black", black.rgb, "310", "403")
    paired = {anchor for _, anchor in conversions()}
    lonely = next(f for f in catalogue(Brand.ANCHOR) if f.number not in paired)
    dialog.picker.search.setText(lonely.number)
    pick_row(dialog, dialog.picker.model.row_of(lonely))
    assert dialog.dmc.text() == "" and dialog.anchor.text() == lonely.number
    assert dialog.rgb == lonely.rgb and dialog.name.text() == lonely.name
    assert dialog.colour().anchor_code == lonely.number and dialog.colour().dmc_code is None


def test_a_dialled_colour_puts_the_nearest_four_first(qtbot):
    dialog = ColourDialog(Project(4, 4, colours=[RED]))
    qtbot.addWidget(dialog)
    dialog.set_rgb("#BD1136")  # as the Colour button's dialog gives it
    picker = dialog.picker
    assert dialog.rgb == "#bd1136" and picker.model.target == "#bd1136"
    assert shown(picker, rows=1) == ["321"] and not picker.table.isColumnHidden(DISTANCE_COLUMN)
    pick_row(dialog, 1)  # the second nearest: its colour is taken, and the list stays as it was
    second = picker.model.shown[1]
    assert dialog.rgb == second.rgb and dialog.dmc.text() == second.number and picker.model.target == "#bd1136"
    picker.search.setText("#000000")  # a colour typed in the search goes before the dialled one
    assert shown(picker, rows=1) == ["310"]
    picker.search.clear()
    assert shown(picker, rows=1) == ["321"]
    picker.set_brand(Brand.ANCHOR)  # the same colour, matched among the other brand's threads
    assert shown(picker, rows=4) == [f.number for f, _ in nearest(catalogue(Brand.ANCHOR), "#bd1136")]


def test_editing_a_colour_of_no_known_thread_shows_the_nearest_first(qtbot):
    plum = Colour("plum", "Plum", "#bd1136", "circle")
    dialog = ColourDialog(Project(4, 4, colours=[plum]), plum)
    qtbot.addWidget(dialog)
    assert dialog.picker.model.target == "#bd1136" and shown(dialog.picker, rows=1) == ["321"]
    assert dialog.rgb == "#bd1136" and dialog.dmc.text() == "" and dialog.picker.current() is None


def test_the_anchor_code_field(qtbot):
    only_anchor = Colour("teal", "Teal", "#3f8796", "circle", None, "1066")
    dialog = ColourDialog(Project(4, 4, colours=[only_anchor]), only_anchor)
    qtbot.addWidget(dialog)
    assert dialog.anchor.text() == "1066" and dialog.dmc.text() == ""
    assert dialog.picker.brand is Brand.ANCHOR and dialog.picker.current() == find("1066", Brand.ANCHOR)
    dialog.anchor.setText("")
    qtbot.keyClicks(dialog.anchor, "403")  # a number typed in moves the list, and changes nothing else
    assert dialog.picker.current() == find("403", Brand.ANCHOR) and dialog.rgb == "#3f8796"
    qtbot.keyClicks(dialog.dmc, "321")
    assert dialog.picker.brand is Brand.DMC and dialog.picker.current() == find("321")
    assert dialog.colour() == Colour("teal", "Teal", "#3f8796", "circle", "321", "403")
