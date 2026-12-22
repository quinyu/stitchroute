"""Picking a palette colour from the DMC list, with favourites first (amendment 15).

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
from stitchroute.flosses import MAX_FAVOURITES, Brand, Favourites, Order, catalogue, find  # noqa: E402
from stitchroute.gui.dialogs import ColourDialog  # noqa: E402
from stitchroute.gui.floss_picker import NO_STAR, STAR, FlossPicker  # noqa: E402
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
    assert (dialog.name.text(), dialog.rgb, dialog.dmc.text()) == ("Red", "#bd1136", "321")
    assert dialog.colour() == Colour("red-2", "Red", "#bd1136", dialog.symbol.currentData(), "321")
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
