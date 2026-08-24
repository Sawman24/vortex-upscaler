"""
Vortex AI Video Upscaler - Interactive Before/After Split Comparison Slider Widget
"""

import os
from PySide6.QtCore import Qt, QRectF, QPointF, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QPixmap, QCursor
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame

class ComparisonSliderWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(400, 300)
        self.setMouseTracking(True)
        
        self.pixmap_left = None   # Original Image
        self.pixmap_right = None  # Upscaled Image
        
        self.split_pos = 0.5  # 0.0 to 1.0
        self.is_dragging_split = False
        self.is_panning = False
        self.last_mouse_pos = QPointF()
        
        self.zoom_level = 1.0  # 1.0 = fit to widget
        self.pan_offset = QPointF(0, 0)
        
        self.left_label_text = "ORIGINAL (Deinterlaced)"
        self.right_label_text = "VORTEX AI 4X (Upscaled)"
        
    def load_images(self, left_path: str, right_path: str):
        """Loads the before and after image files."""
        if os.path.exists(left_path) and os.path.exists(right_path):
            self.pixmap_left = QPixmap(left_path)
            self.pixmap_right = QPixmap(right_path)
            self.reset_view()
            self.update()
            return True
        return False

    def clear(self):
        self.pixmap_left = None
        self.pixmap_right = None
        self.update()

    def reset_view(self):
        self.zoom_level = 1.0
        self.pan_offset = QPointF(0, 0)
        self.split_pos = 0.5
        self.update()

    def zoom_in(self):
        self.zoom_level = min(5.0, self.zoom_level * 1.25)
        self.update()

    def zoom_out(self):
        self.zoom_level = max(0.5, self.zoom_level / 1.25)
        self.update()

    def _get_target_rect(self):
        """Calculates image render rectangle inside widget viewport taking zoom & pan into account."""
        if not self.pixmap_left:
            return QRectF()
            
        w, h = self.width(), self.height()
        img_w, img_h = self.pixmap_left.width(), self.pixmap_left.height()
        
        # Fit scale
        scale_x = w / img_w
        scale_y = h / img_h
        base_scale = min(scale_x, scale_y) * 0.95
        
        final_scale = base_scale * self.zoom_level
        draw_w = img_w * final_scale
        draw_h = img_h * final_scale
        
        x = (w - draw_w) / 2 + self.pan_offset.x()
        y = (h - draw_h) / 2 + self.pan_offset.y()
        
        return QRectF(x, y, draw_w, draw_h)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        
        # Background
        painter.fillRect(self.rect(), QColor("#0e111a"))
        
        if not self.pixmap_left or not self.pixmap_right:
            painter.setPen(QColor("#64748b"))
            painter.setFont(QFont("Segoe UI", 14))
            painter.drawText(self.rect(), Qt.AlignCenter, "No Preview Images Loaded\nClick 'Generate Quality Preview' to view")
            return
            
        target_rect = self._get_target_rect()
        split_x = target_rect.x() + target_rect.width() * self.split_pos
        
        # 1. Draw Right (Upscaled) Image clipped to right of split_x
        painter.save()
        right_clip = QRectF(split_x, target_rect.y(), target_rect.right() - split_x, target_rect.height())
        painter.setClipRect(right_clip)
        painter.drawPixmap(target_rect.toRect(), self.pixmap_right)
        painter.restore()
        
        # 2. Draw Left (Original) Image clipped to left of split_x
        painter.save()
        left_clip = QRectF(target_rect.x(), target_rect.y(), split_x - target_rect.x(), target_rect.height())
        painter.setClipRect(left_clip)
        painter.drawPixmap(target_rect.toRect(), self.pixmap_left)
        painter.restore()
        
        # 3. Draw Split Line
        line_pen = QPen(QColor("#7c3aed"), 3)
        painter.setPen(line_pen)
        painter.drawLine(QPointF(split_x, target_rect.y()), QPointF(split_x, target_rect.bottom()))
        
        # 4. Draw Split Handle Knob
        knob_center = QPointF(split_x, target_rect.center().y())
        knob_radius = 18
        
        # Outer glow
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(124, 58, 237, 60))
        painter.drawEllipse(knob_center, knob_radius + 4, knob_radius + 4)
        
        # Knob Body
        painter.setPen(QPen(QColor("#a78bfa"), 2))
        painter.setBrush(QColor("#1e2230"))
        painter.drawEllipse(knob_center, knob_radius, knob_radius)
        
        # Arrow symbols ◀ ▶
        painter.setPen(QColor("#f8fafc"))
        arrow_font = QFont("Segoe UI", 10, QFont.Bold)
        painter.setFont(arrow_font)
        painter.drawText(QRectF(knob_center.x() - 14, knob_center.y() - 10, 28, 20), Qt.AlignCenter, "◀ ▶")
        
        # 5. Badges / Labels
        badge_font = QFont("Segoe UI", 10, QFont.Bold)
        painter.setFont(badge_font)
        
        # Left Badge
        left_badge_rect = QRectF(target_rect.x() + 16, target_rect.y() + 16, 190, 28)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(15, 23, 42, 210))
        painter.drawRoundedRect(left_badge_rect, 6, 6)
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(left_badge_rect, Qt.AlignCenter, self.left_label_text)
        
        # Right Badge
        right_badge_rect = QRectF(target_rect.right() - 206, target_rect.y() + 16, 190, 28)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(124, 58, 237, 210))
        painter.drawRoundedRect(right_badge_rect, 6, 6)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(right_badge_rect, Qt.AlignCenter, self.right_label_text)

    def mousePressEvent(self, event):
        if not self.pixmap_left:
            return
            
        target_rect = self._get_target_rect()
        split_x = target_rect.x() + target_rect.width() * self.split_pos
        
        if event.button() == Qt.LeftButton:
            # Check if near split handle or within image
            if abs(event.position().x() - split_x) < 25 or target_rect.contains(event.position()):
                self.is_dragging_split = True
                self._update_split_from_mouse(event.position().x())
            else:
                self.is_panning = True
                self.last_mouse_pos = event.position()
        elif event.button() in [Qt.MiddleButton, Qt.RightButton]:
            self.is_panning = True
            self.last_mouse_pos = event.position()
            self.setCursor(QCursor(Qt.ClosedHandCursor))

    def mouseMoveEvent(self, event):
        target_rect = self._get_target_rect()
        split_x = target_rect.x() + target_rect.width() * self.split_pos
        
        if self.is_dragging_split:
            self._update_split_from_mouse(event.position().x())
        elif self.is_panning:
            delta = event.position() - self.last_mouse_pos
            self.pan_offset += delta
            self.last_mouse_pos = event.position()
            self.update()
        else:
            # Hover cursor update
            if abs(event.position().x() - split_x) < 20:
                self.setCursor(QCursor(Qt.SplitHCursor))
            else:
                self.setCursor(QCursor(Qt.ArrowCursor))

    def mouseReleaseEvent(self, event):
        self.is_dragging_split = False
        self.is_panning = False
        self.setCursor(QCursor(Qt.ArrowCursor))

    def mouseDoubleClickEvent(self, event):
        self.reset_view()

    def wheelEvent(self, event):
        if not self.pixmap_left:
            return
            
        delta = event.angleDelta().y()
        if delta > 0:
            self.zoom_in()
        else:
            self.zoom_out()

    def _update_split_from_mouse(self, mouse_x: float):
        target_rect = self._get_target_rect()
        if target_rect.width() > 0:
            rel = (mouse_x - target_rect.x()) / target_rect.width()
            self.split_pos = max(0.0, min(1.0, rel))
            self.update()


class PreviewContainerWidget(QFrame):
    """Encapsulates comparison slider with a modern header toolbar."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("CardFrame")
        self.setProperty("class", "CardFrame")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)
        
        # Toolbar
        header_layout = QHBoxLayout()
        
        title_label = QLabel("🔍 Interactive Quality Comparison")
        title_label.setProperty("class", "CardHeader")
        header_layout.addWidget(title_label)
        
        header_layout.addStretch()
        
        self.btn_zoom_in = QPushButton("Zoom In (+)")
        self.btn_zoom_out = QPushButton("Zoom Out (-)")
        self.btn_reset = QPushButton("Reset View (1:1)")
        
        for b in [self.btn_zoom_in, self.btn_zoom_out, self.btn_reset]:
            header_layout.addWidget(b)
            
        layout.addLayout(header_layout)
        
        # Slider
        self.slider = ComparisonSliderWidget(self)
        layout.addWidget(self.slider, 1)
        
        # Signal bindings
        self.btn_zoom_in.clicked.connect(self.slider.zoom_in)
        self.btn_zoom_out.clicked.connect(self.slider.zoom_out)
        self.btn_reset.clicked.connect(self.slider.reset_view)
        
    def load_images(self, left: str, right: str):
        return self.slider.load_images(left, right)
        
    def clear(self):
        self.slider.clear()
