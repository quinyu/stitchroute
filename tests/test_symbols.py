"""The chart symbols (SPEC 3.2, amendment 30): their geometry, their order and how far apart they look."""

import importlib.util
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from stitchroute.core.symbols import SYMBOL_SHAPES, SYMBOLS, pieces  # noqa: E402
from support import ROOT  # noqa: E402

#: The twelve shapes of SPEC 3.2 before amendment 30; files name their symbols, so these stay.
TWELVE = ("circle", "square", "diamond", "triangle_up", "triangle_down", "triangle_left", "triangle_right", "plus",
          "cross", "star", "hexagon", "heart")


def symbol_order():
    spec = importlib.util.spec_from_file_location("symbol_order", ROOT / "tools" / "symbol_order.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def order():
    return symbol_order()


def test_every_symbol_is_drawn_and_named_once():
    assert sorted(SYMBOL_SHAPES) == sorted(SYMBOLS) and len(set(SYMBOL_SHAPES)) == len(SYMBOL_SHAPES) == 78
    assert set(TWELVE) <= set(SYMBOLS)
    for name in SYMBOL_SHAPES:
        assert name.replace("_", "").isalpha() and name.islower(), name


def test_every_symbol_stays_in_its_unit_box_and_draws_something():
    for name, figures in SYMBOLS.items():
        assert figures, name
        for figure in figures:
            assert figure.fill or figure.stroke, name
            assert figure.path[0][0] == "M", name
            for step in figure.path:
                assert step[0] in "MLCZ", (name, step)
                assert all(-1.0 - 1e-9 <= v <= 1.0 + 1e-9 for v in step[1:]), (name, step)


def test_simplest_first():
    """Fewer pieces never come after more."""
    counts = [pieces(name) for name in SYMBOL_SHAPES]
    assert counts == sorted(counts)
    assert (pieces("circle"), pieces("circle_dot"), pieces("bars"), pieces("hash"), pieces("five_dots")) == (1, 2, 3, 4, 5)


def test_the_order_is_the_one_the_tool_computes(order):
    """Within a number of pieces, each next symbol is the one farthest from its nearest among those before it."""
    assert order.order(SYMBOLS) == list(SYMBOL_SHAPES)


def test_no_two_symbols_look_too_alike(order):
    """At chart size, after the blur of the first Fourier terms. Circle and hexagon are the nearest pair: both were
    among the twelve before amendment 30."""
    pairs = order.closest_pairs(SYMBOLS, 3)
    assert pairs[0][1:] == ("circle", "hexagon") and pairs[0][0] > 0.10
    assert pairs[1][0] > 0.14


def test_a_turned_copy_counts_as_partly_alike(order):
    """The four solid triangles are far apart pixel by pixel but are turns of one shape, so they do not come one after
    another at the start."""
    first = list(SYMBOL_SHAPES[:8])
    assert sum(name.startswith("solid_triangle") for name in first) == 1


def test_the_screen_fills_what_the_pdf_fills(qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QImage, QPainter, QPen

    from stitchroute.gui.symbols import paint_symbol

    def dark_centre(shape: str) -> bool:
        image = QImage(40, 40, QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.white)
        painter = QPainter(image)
        paint_symbol(painter, shape, 20, 20, 30, QPen(QColor("#000000"), 1.5))
        painter.end()
        return QColor(image.pixel(20, 20)).lightness() < 60

    assert dark_centre("solid_square") and dark_centre("disc") and dark_centre("dot")
    assert not dark_centre("square") and not dark_centre("circle") and not dark_centre("triangle_up")
