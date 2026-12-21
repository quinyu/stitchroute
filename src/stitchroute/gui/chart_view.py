"""Read-only chart widget (placeholder for the pattern editor)."""

from __future__ import annotations

from PySide6.QtCore import QLineF, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from stitchroute.core.geometry import Point, Segment
from stitchroute.core.model import Project


class ChartView(QWidget):
    """Draws the grid, the full crosses (over-diagonal on top) and the ornaments."""

    CELL_PX = 28
    MARGIN_PX = 14

    def __init__(self, project: Project, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project = project

    @property
    def project(self) -> Project:
        return self._project

    def set_project(self, project: Project) -> None:
        self._project = project
        self.updateGeometry()
        self.resize(self.sizeHint())
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 (Qt naming)
        return QSize(
            self._project.width * self.CELL_PX + 2 * self.MARGIN_PX,
            self._project.height * self.CELL_PX + 2 * self.MARGIN_PX,
        )

    def _hole(self, point: Point) -> QPointF:
        return QPointF(self.MARGIN_PX + point.x * self.CELL_PX, self.MARGIN_PX + point.y * self.CELL_PX)

    def _line(self, segment: Segment) -> QLineF:
        return QLineF(self._hole(segment.a), self._hole(segment.b))

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 (Qt naming)
        project = self._project
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#ffffff"))

        size = self.CELL_PX
        fabric = QRectF(self.MARGIN_PX, self.MARGIN_PX, project.width * size, project.height * size)
        painter.fillRect(fabric, QColor("#faf7f0"))
        for x in range(project.width + 1):
            painter.setPen(QPen(QColor("#9e9e9e" if x % 10 == 0 else "#dddddd"), 1))
            painter.drawLine(self._hole(Point(x, 0)), self._hole(Point(x, project.height)))
        for y in range(project.height + 1):
            painter.setPen(QPen(QColor("#9e9e9e" if y % 10 == 0 else "#dddddd"), 1))
            painter.drawLine(self._hole(Point(0, y)), self._hole(Point(project.width, y)))

        settings = project.route_settings
        width = max(2.0, size * 0.18)
        for cell in project.cells:
            colour = QColor(project.colour(cell.colour_id).rgb)
            pen = QPen(colour, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            # Under-diagonal first (darker), over-diagonal on top: the same in every cross.
            painter.setPen(QPen(colour.darker(130), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(self._line(cell.diagonal(settings.under_diagonal)))
            painter.setPen(pen)
            painter.drawLine(self._line(cell.diagonal(settings.over_diagonal)))

        for ornament in project.ornaments:
            colour = QColor(project.colour(ornament.colour_id).rgb)
            painter.setPen(QPen(colour, width * 0.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(self._line(ornament.segment))
        painter.end()
