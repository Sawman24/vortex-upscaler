"""
Vortex AI Video Upscaler - Studio Dark Theme & Stylesheet
"""

THEME_COLORS = {
    "bg_main": "#0b0d13",
    "bg_secondary": "#11141d",
    "bg_card": "#171b26",
    "bg_card_hover": "#1e2332",
    "bg_input": "#1a1e2b",
    "border_subtle": "#252b3d",
    "border_focus": "#7c3aed",
    "accent_primary": "#7c3aed",
    "accent_primary_hover": "#8b5cf6",
    "accent_cyan": "#06b6d4",
    "accent_cyan_hover": "#22d3ee",
    "accent_green": "#10b981",
    "accent_yellow": "#f59e0b",
    "accent_red": "#ef4444",
    "text_main": "#f1f5f9",
    "text_muted": "#94a3b8",
    "text_subtle": "#64748b",
}

DARK_STYLESHEET = """
/* Global Window Styling */
QMainWindow, QWidget#CentralWidget {
    background-color: #0b0d13;
    color: #f1f5f9;
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
    font-size: 13px;
}

/* Scrollbars */
QScrollBar:vertical {
    background: #0e111a;
    width: 8px;
    margin: 0px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #2b334a;
    min-height: 24px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background: #7c3aed;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar:horizontal {
    background: #0e111a;
    height: 8px;
    margin: 0px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal {
    background: #2b334a;
    min-width: 24px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal:hover {
    background: #7c3aed;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

/* Glass & Card Panels */
QFrame.CardFrame {
    background-color: #151924;
    border: 1px solid #232a3d;
    border-radius: 10px;
}

QFrame.SubCardFrame {
    background-color: #191e2c;
    border: 1px solid #283045;
    border-radius: 8px;
}

/* Labels */
QLabel {
    color: #f1f5f9;
}
QLabel.SectionTitle {
    font-size: 14px;
    font-weight: 700;
    color: #e2e8f0;
    letter-spacing: 0.5px;
}
QLabel.CardHeader {
    font-size: 15px;
    font-weight: 700;
    color: #ffffff;
}
QLabel.MutedLabel {
    color: #94a3b8;
    font-size: 12px;
}
QLabel.SubtleLabel {
    color: #64748b;
    font-size: 11px;
}
QLabel.BadgeLabel {
    background-color: #232a3d;
    color: #38bdf8;
    border-radius: 4px;
    padding: 3px 8px;
    font-weight: 600;
    font-size: 11px;
}

/* Inputs & Comboboxes */
QComboBox, QLineEdit, QSpinBox {
    background-color: #1a1f2e;
    color: #f8fafc;
    border: 1px solid #2a334a;
    border-radius: 6px;
    padding: 7px 12px;
    font-size: 13px;
    selection-background-color: #7c3aed;
}
QComboBox:hover, QLineEdit:hover {
    border: 1px solid #475569;
}
QComboBox:focus, QLineEdit:focus {
    border: 1px solid #7c3aed;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 26px;
    border-left-width: 0px;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
}
QComboBox QAbstractItemView {
    background-color: #181d2a;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 6px;
    selection-background-color: #7c3aed;
    selection-color: #ffffff;
    padding: 4px;
    outline: none;
}

/* Buttons */
QPushButton {
    background-color: #242c3f;
    color: #f1f5f9;
    border: 1px solid #333e59;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: 600;
    font-size: 13px;
}
QPushButton:hover {
    background-color: #2e374e;
    border-color: #475569;
}
QPushButton:pressed {
    background-color: #1a1f2e;
}
QPushButton:disabled {
    background-color: #161a25;
    color: #475569;
    border-color: #202637;
}

/* Primary Action Button (Gradient Violet) */
QPushButton.PrimaryBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7c3aed, stop:1 #6366f1);
    color: #ffffff;
    border: none;
    font-weight: 700;
    font-size: 14px;
    padding: 10px 20px;
    border-radius: 7px;
}
QPushButton.PrimaryBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8b5cf6, stop:1 #818cf8);
}
QPushButton.PrimaryBtn:pressed {
    background: #6d28d9;
}
QPushButton.PrimaryBtn:disabled {
    background: #252b3d;
    color: #64748b;
}

/* Secondary Action Button (Cyan / Emerald) */
QPushButton.SecondaryBtn {
    background-color: #162a36;
    color: #38bdf8;
    border: 1px solid #0284c7;
    font-weight: 600;
    padding: 9px 18px;
    border-radius: 6px;
}
QPushButton.SecondaryBtn:hover {
    background-color: #1a3749;
    border-color: #38bdf8;
}
QPushButton.SecondaryBtn:disabled {
    background-color: #161a25;
    color: #475569;
    border-color: #202637;
}

/* Preset Segmented Buttons */
QPushButton.PresetBtn {
    background-color: #191e2b;
    color: #94a3b8;
    border: 1px solid #2a334a;
    border-radius: 5px;
    padding: 7px 12px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton.PresetBtn:hover {
    background-color: #232a3d;
    color: #f1f5f9;
}
QPushButton.PresetBtn:checked {
    background-color: #7c3aed;
    color: #ffffff;
    border: 1px solid #9333ea;
}

/* Status / Alert Buttons */
QPushButton.PauseBtn {
    background-color: #382d16;
    color: #fbbf24;
    border: 1px solid #b45309;
}
QPushButton.PauseBtn:hover {
    background-color: #48391b;
}
QPushButton.ResumeBtn {
    background-color: #143324;
    color: #34d399;
    border: 1px solid #059669;
}
QPushButton.ResumeBtn:hover {
    background-color: #1c4531;
}
QPushButton.StopBtn {
    background-color: #381a1d;
    color: #f87171;
    border: 1px solid #dc2626;
}
QPushButton.StopBtn:hover {
    background-color: #4a1f23;
}

/* Tabs */
QTabWidget::pane {
    border: 1px solid #232a3d;
    background-color: #12151f;
    border-radius: 10px;
    top: -1px;
}
QTabBar::tab {
    background-color: #151924;
    color: #94a3b8;
    padding: 10px 22px;
    font-weight: 600;
    font-size: 13px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    margin-right: 4px;
    border: 1px solid #232a3d;
    border-bottom: none;
}
QTabBar::tab:hover {
    background-color: #1c2232;
    color: #f1f5f9;
}
QTabBar::tab:selected {
    background-color: #12151f;
    color: #a78bfa;
    border-top: 2px solid #8b5cf6;
}

/* Progress Bar */
QProgressBar {
    background-color: #181d2a;
    border: 1px solid #2a334a;
    border-radius: 6px;
    height: 12px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7c3aed, stop:1 #38bdf8);
    border-radius: 5px;
}

/* Table and List Views */
QTableWidget, QListWidget {
    background-color: #151924;
    color: #f8fafc;
    border: 1px solid #232a3d;
    border-radius: 8px;
    gridline-color: #232a3d;
    selection-background-color: #283046;
    selection-color: #ffffff;
}
QHeaderView::section {
    background-color: #1a1f2d;
    color: #94a3b8;
    padding: 6px 10px;
    border: none;
    border-bottom: 1px solid #2b344c;
    font-weight: 600;
    font-size: 12px;
}

/* Status Bar */
QStatusBar {
    background-color: #0c0e15;
    color: #94a3b8;
    border-top: 1px solid #1a202e;
    font-size: 12px;
}

/* Tooltips */
QToolTip {
    background-color: #1f2535;
    color: #f8fafc;
    border: 1px solid #3b4560;
    padding: 5px 8px;
    border-radius: 4px;
    font-size: 12px;
}
"""
