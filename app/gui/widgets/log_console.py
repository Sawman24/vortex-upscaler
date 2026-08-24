"""
Vortex AI Video Upscaler - Real-time Colorized Log Console Widget
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QTextCursor, QColor
from PySide6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit, QPushButton, QApplication

class LogConsoleWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("CardFrame")
        self.setProperty("class", "CardFrame")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        
        # Header
        header_layout = QHBoxLayout()
        
        title = QLabel("💻 Live Processing Console")
        title.setProperty("class", "CardHeader")
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        self.autoscroll_btn = QPushButton("Auto-Scroll: ON")
        self.autoscroll_btn.setCheckable(True)
        self.autoscroll_btn.setChecked(True)
        self.autoscroll_btn.clicked.connect(self._toggle_autoscroll)
        header_layout.addWidget(self.autoscroll_btn)
        
        self.copy_btn = QPushButton("Copy")
        self.copy_btn.clicked.connect(self._copy_logs)
        header_layout.addWidget(self.copy_btn)
        
        self.clear_btn = QPushButton("Clear")
        self.clear_btn.clicked.connect(self.clear_logs)
        header_layout.addWidget(self.clear_btn)
        
        layout.addLayout(header_layout)
        
        # Console text edit
        self.text_edit = QTextEdit(self)
        self.text_edit.setReadOnly(True)
        self.text_edit.setFont(QFont("Consolas", 10))
        self.text_edit.setStyleSheet("""
            QTextEdit {
                background-color: #0c0e15;
                color: #cbd5e1;
                border: 1px solid #1e2433;
                border-radius: 6px;
                padding: 8px;
            }
        """)
        layout.addWidget(self.text_edit, 1)
        
    def _toggle_autoscroll(self):
        if self.autoscroll_btn.isChecked():
            self.autoscroll_btn.setText("Auto-Scroll: ON")
            self._scroll_to_bottom()
        else:
            self.autoscroll_btn.setText("Auto-Scroll: OFF")

    def _copy_logs(self):
        clipboard = QApplication.clipboard()
        clipboard.setText(self.text_edit.toPlainText())

    def clear_logs(self):
        self.text_edit.clear()

    def append_log(self, text: str):
        """Colorizes log line and appends to console."""
        # Colorize prefix
        line_html = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        
        if "[+]" in line_html:
            line_html = line_html.replace("[+]", '<span style="color: #34d399; font-weight: bold;">[+]</span>')
            line_html = f'<span style="color: #6ee7b7;">{line_html}</span>'
        elif "[-]" in line_html or "error" in line_html.lower() or "failed" in line_html.lower():
            line_html = line_html.replace("[-]", '<span style="color: #f87171; font-weight: bold;">[-]</span>')
            line_html = f'<span style="color: #fca5a5;">{line_html}</span>'
        elif "[*]" in line_html:
            line_html = line_html.replace("[*]", '<span style="color: #38bdf8; font-weight: bold;">[*]</span>')
            line_html = f'<span style="color: #e2e8f0;">{line_html}</span>'
        else:
            line_html = f'<span style="color: #94a3b8;">{line_html}</span>'
            
        self.text_edit.append(line_html)
        
        if self.autoscroll_btn.isChecked():
            self._scroll_to_bottom()

    def _scroll_to_bottom(self):
        scrollbar = self.text_edit.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
