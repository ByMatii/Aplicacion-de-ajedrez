"""Advantage-over-time graph: White's share (same logistic curve as the bar) after every move.

Click anywhere to ask for that position (`ply_selected` = number of plies played in it).
"""
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from core.evaluator import white_share

MARGIN = 6


class EvalGraphWidget(QWidget):
    ply_selected = Signal(int)

    def __init__(self):
        super().__init__()
        self.series: list[int | None] = []  # cp (White POV) per position: start, after ply 1, ...
        self.markers: list[int] = []  # position indices to highlight (key moments)
        self.current: int | None = None  # position being reviewed
        self.setFixedHeight(90)
        self.setCursor(Qt.PointingHandCursor)

    def set_data(self, series, markers, current=None):
        self.series, self.markers, self.current = list(series), list(markers), current
        self.update()

    # geometry ---------------------------------------------------------------
    def _x(self, i: int) -> float:
        n = len(self.series) - 1
        usable = self.width() - 2 * MARGIN
        return MARGIN + (usable * i / n if n > 0 else usable / 2)

    def _y(self, cp: int) -> float:
        return self.height() * (1 - white_share(cp))

    def index_at(self, x: float) -> int | None:
        n = len(self.series) - 1
        if n < 0:
            return None
        if n == 0:
            return 0
        usable = max(1, self.width() - 2 * MARGIN)
        return min(max(round((x - MARGIN) / usable * n), 0), n)

    def _select(self, x: float):
        i = self.index_at(x)
        if i is not None:
            self.ply_selected.emit(i)

    def mousePressEvent(self, event):
        self._select(event.position().x())

    # drawing ----------------------------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#333"))
        known = [(i, cp) for i, cp in enumerate(self.series) if cp is not None]
        if len(self.series) >= 2 and known:
            p.setRenderHint(QPainter.Antialiasing)
            points = [QPointF(self._x(i), self._y(cp)) for i, cp in known]
            area = QPolygonF([QPointF(points[0].x(), h), *points, QPointF(points[-1].x(), h)])
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#eee"))
            p.drawPolygon(area)
            p.setPen(QPen(QColor(128, 128, 128, 150), 1, Qt.DashLine))
            p.drawLine(0, h // 2, w, h // 2)
            p.setPen(QPen(QColor("#888"), 1.5))
            p.drawPolyline(QPolygonF(points))
            p.setPen(QPen(QColor("#fff"), 1))
            p.setBrush(QColor(220, 60, 50))
            for i in self.markers:
                if 0 <= i < len(self.series) and self.series[i] is not None:
                    p.drawEllipse(QPointF(self._x(i), self._y(self.series[i])), 3.5, 3.5)
            if self.current is not None and 0 <= self.current < len(self.series):
                p.setPen(QPen(QColor(246, 246, 105), 2))
                p.drawLine(QPointF(self._x(self.current), 0), QPointF(self._x(self.current), h))
        p.end()
