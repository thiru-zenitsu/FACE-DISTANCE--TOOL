"""
FaceSense dashboard window -- brass/graphite optical-instrument styling.

Assembles the camera feed panel (with a reticle overlay, not a plain rectangle)
alongside the instrument cluster: DistanceAngleDial, three MeterStrips, and a
scrolling ScopeTrace.

NOTE: distance-from-bbox-height and the "cue match" figure are placeholder
estimates (I don't have your original tool's calibration/algorithm, only the
screenshot). See the calibration constants below and tune them for your setup,
or swap in your existing distance.py / head_pose.py logic if you already have
something more accurate there.
"""

import time

import cv2
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap, QColor
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QLabel, QVBoxLayout, QHBoxLayout, QFrame,
)

from vision.face_detector import FaceDetector
from ui.Instrument import (
    DistanceAngleDial, MeterStrip, ScopeTrace,
    BG_PANEL, GRID_LINE, IVORY_DIM, BRASS, ALERT, GOOD,
    mono_font, sans_font,
)

# Rough calibration: bbox height (fraction of frame height) -> distance.
# Stand at a known distance, note the printed bbox height fraction, and
# update these two constants for real accuracy.
KNOWN_DISTANCE_CM = 60.0
KNOWN_BBOX_HEIGHT_FRAC = 0.42


class StatusPill(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(28)
        self.set_state("SEARCHING", IVORY_DIM)

    def set_state(self, text, color: QColor):
        self.setText(f"\u25cf  {text}")
        self.setFont(mono_font(10))
        self.setStyleSheet(f"""
            QLabel {{
                color: {color.name()};
                background-color: rgba(255, 255, 255, 10);
                border: 1px solid {color.name()};
                border-radius: 14px;
                padding: 0 14px;
            }}
        """)


class Dashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FaceSense \u2014 Instrument Panel")
        self.setStyleSheet(f"background-color: {BG_PANEL.name()};")
        self.resize(1180, 640)

        self.face_detector = FaceDetector()
        self.cap = cv2.VideoCapture(0)
        self._prev_frame_time = None

        self._build_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(30)

    # ---------- UI construction ----------

    def _build_ui(self):
        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(20, 16, 20, 16)
        root_layout.setSpacing(14)

        header = QHBoxLayout()
        title = QLabel("FACESENSE")
        title.setFont(mono_font(16))
        title.setStyleSheet(f"color: {BRASS.name()};")
        header.addWidget(title)
        header.addStretch()

        self.status_pill = StatusPill()
        header.addWidget(self.status_pill)

        self.fps_label = QLabel("-- FPS")
        self.fps_label.setFont(mono_font(11))
        self.fps_label.setStyleSheet(f"color: {IVORY_DIM.name()}; margin-left: 14px;")
        header.addWidget(self.fps_label)

        root_layout.addLayout(header)

        split = QHBoxLayout()
        split.setSpacing(16)

        cam_frame = QFrame()
        cam_frame.setStyleSheet(
            f"background-color: black; border: 1px solid {GRID_LINE.name()}; border-radius: 6px;"
        )
        cam_layout = QVBoxLayout(cam_frame)
        cam_layout.setContentsMargins(0, 0, 0, 0)
        self.cam_label = QLabel()
        self.cam_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cam_label.setMinimumSize(560, 420)
        cam_layout.addWidget(self.cam_label)
        split.addWidget(cam_frame, 3)

        instr_col = QVBoxLayout()
        instr_col.setSpacing(14)

        self.dial = DistanceAngleDial()
        instr_col.addWidget(self.dial, alignment=Qt.AlignmentFlag.AlignHCenter)

        meters_frame = QFrame()
        meters_layout = QVBoxLayout(meters_frame)
        meters_layout.setSpacing(10)
        self.meter_detection = MeterStrip("Detection confidence")
        self.meter_cue = MeterStrip("Cue match (placeholder)")
        self.meter_stability = MeterStrip("Stability", unit=" cm")
        meters_layout.addWidget(self.meter_detection)
        meters_layout.addWidget(self.meter_cue)
        meters_layout.addWidget(self.meter_stability)
        instr_col.addWidget(meters_frame)

        instr_col.addStretch()
        split.addLayout(instr_col, 2)

        root_layout.addLayout(split)

        trace_label = QLabel("DISTANCE TRACE")
        trace_label.setFont(sans_font(9))
        trace_label.setStyleSheet(f"color: {IVORY_DIM.name()};")
        root_layout.addWidget(trace_label)

        self.scope = ScopeTrace()
        root_layout.addWidget(self.scope)

        self.setCentralWidget(root)

    # ---------- frame loop ----------

    def _tick(self):
        ret, frame = self.cap.read()
        if not ret:
            return

        results = self.face_detector.detect(frame)
        h, w, _ = frame.shape

        distance_cm = None
        angle_deg = 0.0
        detection_conf = 0.0

        if results.detections:
            detection = results.detections[0]
            detection_conf = detection.score[0] * 100 if detection.score else 0.0

            bbox = detection.location_data.relative_bounding_box
            x = int(bbox.xmin * w)
            y = int(bbox.ymin * h)
            bw = int(bbox.width * w)
            bh = int(bbox.height * h)

            if bbox.height > 0:
                distance_cm = KNOWN_DISTANCE_CM * (KNOWN_BBOX_HEIGHT_FRAC / bbox.height)

            face_cx = bbox.xmin + bbox.width / 2
            angle_deg = (face_cx - 0.5) * 90  # -45..+45 across frame width

            self._draw_reticle(frame, x, y, bw, bh)
            self.status_pill.set_state(self._zone_text(distance_cm), self._zone_color(distance_cm))
        else:
            self.status_pill.set_state("SEARCHING", IVORY_DIM)

        self.dial.set_reading(distance_cm, angle_deg)
        self.meter_detection.set_value(detection_conf)
        self.meter_cue.set_value(min(100, detection_conf + 3))
        self.meter_stability.set_value(self._stability_estimate())

        if distance_cm is not None:
            self.scope.push(distance_cm)

        self._update_fps()
        self._render_frame(frame)

    def _zone_text(self, d):
        if d is None:
            return "SEARCHING"
        if d < 40:
            return "TOO CLOSE"
        if d > 100:
            return "TOO FAR"
        return "IDEAL"

    def _zone_color(self, d):
        if d is None:
            return IVORY_DIM
        if d < 40 or d > 110:
            return ALERT
        if 50 <= d <= 85:
            return GOOD
        return BRASS

    def _stability_estimate(self):
        pts = list(self.scope.points)[-30:]
        if len(pts) < 2:
            return 0.0
        return max(pts) - min(pts)

    def _draw_reticle(self, frame, x, y, bw, bh):
        color = (199, 192, 99)  # BGR brass
        bracket, thickness = 18, 2
        corners = [
            ((x, y), (x + bracket, y), (x, y + bracket)),
            ((x + bw, y), (x + bw - bracket, y), (x + bw, y + bracket)),
            ((x, y + bh), (x + bracket, y + bh), (x, y + bh - bracket)),
            ((x + bw, y + bh), (x + bw - bracket, y + bh), (x + bw, y + bh - bracket)),
        ]
        for corner, h_end, v_end in corners:
            cv2.line(frame, corner, h_end, color, thickness)
            cv2.line(frame, corner, v_end, color, thickness)

        cx, cy = x + bw // 2, y + bh // 2
        cv2.drawMarker(frame, (cx, cy), color, markerType=cv2.MARKER_CROSS,
                        markerSize=14, thickness=1)

    def _update_fps(self):
        now = time.time()
        if self._prev_frame_time is not None:
            fps = 1.0 / max(1e-6, now - self._prev_frame_time)
            self.fps_label.setText(f"{fps:.1f} FPS")
        self._prev_frame_time = now

    def _render_frame(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888)
        pix = QPixmap.fromImage(img).scaled(
            self.cam_label.width(), self.cam_label.height(),
            Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation,
        )
        self.cam_label.setPixmap(pix)

    def closeEvent(self, event):
        self.cap.release()
        super().closeEvent(event)