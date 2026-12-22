"""The core must run without any GUI toolkit."""

import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
PACKAGE = SRC / "stitchroute"
QT_MODULES = {"PySide6", "PySide2", "PyQt5", "PyQt6", "shiboken6", "shiboken2"}


def test_only_the_gui_package_imports_qt():
    offenders = []
    for path in sorted(PACKAGE.rglob("*.py")):
        if path.relative_to(PACKAGE).parts[0] == "gui":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                names = {(node.module or "").split(".")[0]}
            else:
                continue
            if names & QT_MODULES:
                offenders.append(f"{path.relative_to(SRC)}:{node.lineno}")
    assert offenders == []


def test_importing_the_core_loads_no_qt():
    code = (
        "import sys, stitchroute.core, stitchroute.core.samples, stitchroute.routing, "
        "stitchroute.export, stitchroute.export.stats, stitchroute.editing, stitchroute.cli\n"
        "print(sorted(m for m in sys.modules if m.split('.')[0] in %r))" % (QT_MODULES,)
    )
    env = dict(os.environ, PYTHONPATH=str(SRC))
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "[]"


def test_only_export_pdf_loads_reportlab():
    code = (
        "import sys, stitchroute.core, stitchroute.core.samples, stitchroute.routing, "
        "stitchroute.export, stitchroute.export.stats, stitchroute.editing, stitchroute.cli\n"
        "print(sorted(m for m in sys.modules if m.split('.')[0] == 'reportlab'))"
    )
    env = dict(os.environ, PYTHONPATH=str(SRC))
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "[]"


def test_the_gui_loads_reportlab_only_to_export():
    pytest.importorskip("PySide6.QtWidgets")
    code = (
        "import sys, stitchroute.gui.main_window\n"
        "print(sorted(m for m in sys.modules if m.split('.')[0] == 'reportlab'))"
    )
    env = dict(os.environ, PYTHONPATH=str(SRC), QT_QPA_PLATFORM="offscreen")
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "[]"
