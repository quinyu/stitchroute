"""Smoke tests for the GUI entry point and window. Skipped when PySide6 is not installed."""

import os
import sys

import pytest

from stitchroute.gui import app


def test_main_explains_missing_pyside6(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", None)  # makes the import fail
    assert app.main(["stitchroute"]) == 2
    assert "pip install 'stitchroute[gui]'" in capsys.readouterr().err


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    return widgets.QApplication.instance() or widgets.QApplication([])


def test_main_window_shows_the_demo_chart(qapp, tmp_path):
    from PySide6.QtGui import QColor

    from stitchroute.core import serialization
    from stitchroute.core.samples import demo_project
    from stitchroute.gui.main_window import MainWindow

    window = MainWindow()
    window.resize(900, 700)
    window.show()
    qapp.processEvents()
    canvas = window.canvas
    canvas.set_zoom(30)
    assert canvas.project == demo_project()
    assert "Demo diamond" in window.windowTitle()

    image = canvas.viewport().grab().toImage()
    # The centre of rose cell (3, 3) shows the over-diagonal, drawn last in the true colour.
    centre = canvas.to_view(3.5, 3.5).toPoint()
    assert image.pixelColor(centre) == QColor("#c2185b")

    path = tmp_path / "p.stitchroute.json"
    serialization.save(demo_project(), path)
    assert window.open_path(path)
    assert path.name in window.windowTitle()
    window.close()
