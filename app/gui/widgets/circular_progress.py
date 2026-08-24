"""
Vortex AI Video Upscaler - Circular Progress Radial Meter
"""

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QConicalGradient, QBrush
from PySide6.QtWidgets import QWidget

class CircularProgressWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(180, 180)
        self._progress = 0.0  # 0.0 to 100.0
        self._status_text = "Ready"
        self._status_color = QColor("#94a3b8")
        
    def set_progress(self, val: float, status_text: str = None, status_color: str = None):
        self._progress = max(0.0, min(100.0, float(val)))
        if status_text is not None:
            self._status_text = status_text
        if status_color is not None:
            self._status_color = QColor(status_color)
        self.update()
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        width = self.width()
        height = self.height()
        size = min(width, height) - 20
        rect = QRectF((width - size) / 2, (height - size) / 2, size, size)
        
        pen_width = 12
        arc_rect = rect.adjusted(pen_width / 2, pen_width / 2, -pen_width / 2, -pen_width / 2)
        
        # 1. Background Circle
        bg_pen = QPen(QColor("#1e2433"), pen_width, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(bg_pen)
        painter.drawArc(arc_rect, 0, 360 * 16)
        
        # 2. Progress Arc with Gradient
        if self._progress > 0.1:
            grad = QConicalGradient(rect.center(), -90)
            grad.setColorAt(0.0, QColor("#8b5cf6"))
            grad.setColorAt(0.5, QColor("#38bdf8"))
            grad.setColorAt(1.0, QColor("#8b5cf6"))
            
            prog_pen = QPen(QBrush(grad), pen_width, Qt.SolidLine, Qt.RoundCap)
            painter.setPen(prog_pen)
            
            # Draw arc starting at top (-90 deg = 90 in Qt 1/16th degs)
            span_angle = int(-self._progress * 3.6 * 16)
            painter.drawArc(arc_rect, 90 * 16, span_angle)
            
        # 3. Center Text (Percentage & Status)
        # Percentage
        percent_font = QFont("Segoe UI", 26, QFont.Bold)
        painter.setFont(percent_font)
        painter.setPen(QColor("#f8fafc"))
        
        percent_str = f"{self._progress:.1f}%" if self._progress < 99.9 or self._progress == 100.0 else f"{int(self._progress)}%"
        
        # Draw percentage slightly above center
        text_rect = QRectF(rect.x(), rect.y() + size * 0.28, size, size * 0.3)
        painter.drawText(text_rect, Qt.AlignCenter, percent_str)
        
        # Status Badge text below center
        status_font = QFont("Segoe UI", 11, QFont.DemiBold)
        painter.setFont(status_font)
        painter.setPen(self._status_color)
        
        badge_rect = QRectF(rect.x(), rect.y() + size * 0.58, size, size * 0.2)
        painter.drawText(badge_rect, Qt.AlignCenter, self._status_text.upper())
