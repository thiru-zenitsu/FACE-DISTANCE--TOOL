"""
Custom instrument-panel widgets for the FaceSense dashboard.

Visual language: brass-and-graphite optical instrument (rangefinder / phoropter),
deliberately NOT a generic dark SaaS dashboard with progress bars.
"""

import math
from collections import deque

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QPainterPath
from PySide6.QtWidgets import QWidget

# ---- Palette tokens ----
BG_PANEL = QColor("#1F2126")
GRID_LINE = QColor("#2B2E35")
IVORY = QColor("#EDEAE0")
IVORY_DIM = QColor("#9B9890")
BRASS = QColor("#C9A063")
CYAN = QColor("#6EC8C4")
ALERT = QColor("#E2593E")
GOOD = QColor("#8FBF7F")

MONO_FAMILY = "JetBrains Mono"
SANS_FAMILY = "IBM Plex Sans"


def mono_font(size, weight=QFont.Weight.DemiBold):
    f = QFont(MONO_FAMILY, size)
    f.setStyleHint(QFont.StyleHint.Monospace)
    f.setWeight(weight)
    return f


def sans_font(size, weight=QFont.Weight.Normal):
    f = QFont(SANS_FAMILY, size)
    f.setWeight(weight)
    return f


class DistanceAngleDial(QWidget):
    """
    Signature instrument: ONE dial encodes both distance (arc fill + zone color)
    and deviation angle (a thin needle) -- like a combined rangefinder/compass face.
    """

    def __init__(self, parent=None, min_cm=20, max_cm=120, ideal=(50, 85)):
        super().__init__(parent)
        self.min_cm = min_cm
        self.max_cm = max_cm
        self.ideal = ideal
        self.distance_cm = None
        self.angle_deg = 0.0
        self.setMinimumSize(240, 240)

    def set_reading(self, distance_cm, angle_deg):
        self.distance_cm = distance_cm
        self.angle_deg = angle_deg
        self.update()

    def zone_color(self, d):
        if d is None:
            return IVORY_DIM
        lo, hi = self.ideal
        if lo <= d <= hi:
            return GOOD
        if d < lo - 15 or d > hi + 25:
            return ALERT
        return BRASS

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        side = min(self.width(), self.height())
        rect = QRectF(
            (self.width() - side) / 2 + 12,
            (self.height() - side) / 2 + 12,
            side - 24,
            side - 24,
        )

        start_angle = 210  # Qt angle convention: 0 = 3 o'clock, CCW positive
        span_angle = -240

        pen = QPen(GRID_LINE, 14, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, start_angle * 16, span_angle * 16)

        if self.distance_cm is not None:
            d = max(self.min_cm, min(self.max_cm, self.distance_cm))
            frac = (d - self.min_cm) / (self.max_cm - self.min_cm)
            fill_pen = QPen(
                self.zone_color(self.distance_cm), 14,
                Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
            )
            p.setPen(fill_pen)
            p.drawArc(rect, start_angle * 16, int(span_angle * frac * 16))

        # ideal-zone tick marks
        p.setPen(QPen(IVORY_DIM, 1))
        cx, cy = rect.center().x(), rect.center().y()
        for cm in (self.ideal[0], self.ideal[1]):
            frac = (cm - self.min_cm) / (self.max_cm - self.min_cm)
            ang = math.radians(start_angle + span_angle * frac)
            r_out = side / 2 - 4
            r_in = side / 2 - 16
            p.drawLine(
                QPointF(cx + r_in * math.cos(ang), cy - r_in * math.sin(ang)),
                QPointF(cx + r_out * math.cos(ang), cy - r_out * math.sin(ang)),
            )

        # deviation-angle needle (cyan), 0deg = straight up, +/-45deg range
        needle_len = side / 2 - 30
        needle_ang = math.radians(90 - self.angle_deg)
        nx = cx + needle_len * math.cos(needle_ang)
        ny = cy - needle_len * math.sin(needle_ang)
        p.setPen(QPen(CYAN, 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(cx, cy), QPointF(nx, ny))
        p.setBrush(QBrush(CYAN))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), 4, 4)

        # center readout
        p.setPen(IVORY)
        p.setFont(mono_font(28, QFont.Weight.Bold))
        val_text = f"{self.distance_cm:.1f}" if self.distance_cm is not None else "--.-"
        p.drawText(rect.adjusted(0, -8, 0, -8), Qt.AlignmentFlag.AlignCenter, val_text)

        p.setFont(sans_font(10))
        p.setPen(IVORY_DIM)
        p.drawText(rect.adjusted(0, 26, 0, 26), Qt.AlignmentFlag.AlignCenter, "CM  \u00b7  DISTANCE")

        p.setFont(mono_font(12))
        p.setPen(CYAN)
        sign = "L" if self.angle_deg < 0 else ("R" if self.angle_deg > 0 else "\u00b7")
        p.drawText(
            rect.adjusted(0, 48, 0, 48), Qt.AlignmentFlag.AlignCenter,
            f"{abs(self.angle_deg):.1f}\u00b0 {sign}",
        )


class MeterStrip(QWidget):
    """A slim instrument-style sub-gauge for a single 0-100 metric."""

    def __init__(self, label, unit="%", parent=None):
        super().__init__(parent)
        self.label = label
        self.unit = unit
        self.value = 0.0
        self.setMinimumHeight(46)

    def set_value(self, v):
        self.value = v
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        p.setFont(sans_font(9))
        p.setPen(IVORY_DIM)
        p.drawText(0, 0, w, 16, Qt.AlignmentFlag.AlignLeft, self.label.upper())

        p.setFont(mono_font(11, QFont.Weight.DemiBold))
        p.setPen(IVORY)
        p.drawText(0, 0, w, 16, Qt.AlignmentFlag.AlignRight, f"{self.value:.0f}{self.unit}")

        track_y, track_h = 28, 6
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(GRID_LINE))
        p.drawRoundedRect(0, track_y, w, track_h, 3, 3)

        frac = max(0.0, min(1.0, self.value / 100.0))
        p.setBrush(QBrush(BRASS))
        p.drawRoundedRect(0, track_y, int(w * frac), track_h, 3, 3)

        p.setPen(QPen(BG_PANEL, 1))
        for t in (0.25, 0.5, 0.75):
            x = int(w * t)
            p.drawLine(x, track_y, x, track_y + track_h)


class ScopeTrace(QWidget):
    """Scrolling oscilloscope-style trace for distance history, on a measured dark grid."""

    def __init__(self, parent=None, max_points=180, y_min=20, y_max=120):
        super().__init__(parent)
        self.points = deque(maxlen=max_points)
        self.y_min = y_min
        self.y_max = y_max
        self.setMinimumHeight(120)

    def push(self, value):
        self.points.append(value)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        p.fillRect(self.rect(), BG_PANEL)

        p.setPen(QPen(GRID_LINE, 1))
        for i in range(1, 6):
            y = h * i / 6
            p.drawLine(0, int(y), w, int(y))
        for i in range(1, 10):
            x = w * i / 10
            p.drawLine(int(x), 0, int(x), h)

        if len(self.points) < 2:
            return

        path = QPainterPath()
        n = len(self.points)
        span = (self.y_max - self.y_min) or 1
        for i, val in enumerate(self.points):
            x = w * i / (n - 1)
            frac = max(0.0, min(1.0, (val - self.y_min) / span))
            y = h - frac * h
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)

        p.setPen(QPen(CYAN, 2))
        p.drawPath(path)

        last_y = h - max(0.0, min(1.0, (self.points[-1] - self.y_min) / span)) * h
        p.setBrush(QBrush(CYAN))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(w - 3, last_y), 3, 3)