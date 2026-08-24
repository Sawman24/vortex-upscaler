"""
Vortex AI Video Upscaler - Custom UI Card Widgets
"""

import os
import subprocess
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QGridLayout, QWidget, QSizePolicy
)

class StatBox(QFrame):
    """Modern KPI metric box with high-contrast value and uppercase muted label."""
    def __init__(self, title: str, initial_value: str = "-", value_color: str = "#f8fafc", parent=None):
        super().__init__(parent)
        self.setObjectName("SubCardFrame")
        self.setProperty("class", "SubCardFrame")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)
        
        self.lbl_val = QLabel(initial_value)
        self.lbl_val.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {value_color};")
        self.lbl_val.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_val)
        
        self.lbl_title = QLabel(title.upper())
        self.lbl_title.setProperty("class", "SubtleLabel")
        self.lbl_title.setStyleSheet("font-size: 10px; font-weight: 700; color: #64748b; letter-spacing: 0.5px;")
        self.lbl_title.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_title)
        
    def set_value(self, val: str):
        self.lbl_val.setText(str(val))


class VideoMetadataCard(QFrame):
    """Displays key metadata (Resolution, FPS, Duration, Size, Frames) for the selected video."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("SubCardFrame")
        self.setProperty("class", "SubCardFrame")
        
        grid = QGridLayout(self)
        grid.setContentsMargins(12, 10, 12, 10)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        
        self.lbl_res = self._create_row(grid, 0, "Resolution", "-")
        self.lbl_fps = self._create_row(grid, 1, "Framerate", "-")
        self.lbl_dur = self._create_row(grid, 2, "Duration", "-")
        self.lbl_size = self._create_row(grid, 3, "File Size", "-")
        self.lbl_frames = self._create_row(grid, 4, "Total Frames", "-")
        
    def _create_row(self, grid, row, label_text, default_val):
        lbl = QLabel(label_text)
        lbl.setProperty("class", "MutedLabel")
        grid.addWidget(lbl, row, 0)
        
        val = QLabel(default_val)
        val.setStyleSheet("font-weight: 600; color: #38bdf8;")
        val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        grid.addWidget(val, row, 1)
        return val

    def update_metadata(self, meta: dict):
        if not meta:
            self.lbl_res.setText("-")
            self.lbl_fps.setText("-")
            self.lbl_dur.setText("-")
            self.lbl_size.setText("-")
            self.lbl_frames.setText("-")
            return
            
        w = meta.get("width", 720)
        h = meta.get("height", 480)
        self.lbl_res.setText(f"{w} x {h}")
        
        fps = meta.get("framerate", 29.97)
        self.lbl_fps.setText(f"{fps:.2f} fps")
        
        dur_sec = int(meta.get("duration", 0))
        m, s = divmod(dur_sec, 60)
        h_dur, m = divmod(m, 60)
        self.lbl_dur.setText(f"{h_dur:02d}:{m:02d}:{s:02d}" if h_dur > 0 else f"{m:02d}:{s:02d}")
        
        size_mb = meta.get("size_mb", 0)
        if size_mb > 1024:
            self.lbl_size.setText(f"{size_mb / 1024:.2f} GB")
        else:
            self.lbl_size.setText(f"{size_mb:.1f} MB")
            
        frames = meta.get("total_frames", 0)
        self.lbl_frames.setText(f"{frames:,}")


class OutputVideoCard(QFrame):
    """Card for completed upscaled videos in the output gallery."""
    play_requested = Signal(str)
    reveal_requested = Signal(str)
    delete_requested = Signal(str)

    def __init__(self, file_path: str, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.setObjectName("CardFrame")
        self.setProperty("class", "CardFrame")
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(12)
        
        # Icon
        icon_lbl = QLabel("🎬")
        icon_lbl.setStyleSheet("font-size: 24px;")
        layout.addWidget(icon_lbl)
        
        # File info
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        
        filename = os.path.basename(file_path)
        name_lbl = QLabel(filename)
        name_lbl.setStyleSheet("font-weight: 700; font-size: 13px; color: #f8fafc;")
        info_layout.addWidget(name_lbl)
        
        size_bytes = os.path.getsize(file_path) if os.path.exists(file_path) else 0
        size_mb = size_bytes / (1024 * 1024)
        size_str = f"{size_mb / 1024:.2f} GB" if size_mb > 1024 else f"{size_mb:.1f} MB"
        
        meta_lbl = QLabel(f"Size: {size_str}  •  Format: Progressive MP4 (1080p/4K)")
        meta_lbl.setProperty("class", "MutedLabel")
        info_layout.addWidget(meta_lbl)
        
        layout.addLayout(info_layout, 1)
        
        # Actions
        self.btn_play = QPushButton("▶ Play Video")
        self.btn_play.setProperty("class", "SecondaryBtn")
        self.btn_play.clicked.connect(lambda: self.play_requested.emit(self.file_path))
        layout.addWidget(self.btn_play)
        
        self.btn_reveal = QPushButton("📁 Show in Explorer")
        self.btn_reveal.clicked.connect(lambda: self.reveal_requested.emit(self.file_path))
        layout.addWidget(self.btn_reveal)
        
        self.btn_delete = QPushButton("🗑️")
        self.btn_delete.setToolTip("Delete video")
        self.btn_delete.clicked.connect(lambda: self.delete_requested.emit(self.file_path))
        layout.addWidget(self.btn_delete)
