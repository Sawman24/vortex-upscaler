"""
Vortex AI Video Upscaler - Main Studio Desktop Window
"""

import os
import sys
import json
import time
import shutil
import subprocess
from PySide6.QtCore import Qt, QTimer, QThread, Signal, Slot, QUrl
from PySide6.QtGui import QIcon, QFont, QColor, QDesktopServices, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QSplitter,
    QLabel, QPushButton, QComboBox, QFileDialog, QTabWidget, QFrame,
    QProgressBar, QScrollArea, QMessageBox, QStatusBar, QHeaderView,
    QTableWidget, QTableWidgetItem, QAbstractItemView, QButtonGroup, QSpinBox
)

from app.gui.theme import DARK_STYLESHEET, THEME_COLORS
from app.gui.widgets.circular_progress import CircularProgressWidget
from app.gui.widgets.comparison_slider import PreviewContainerWidget
from app.gui.widgets.log_console import LogConsoleWidget
from app.gui.widgets.video_cards import StatBox, VideoMetadataCard, OutputVideoCard
from app.upscaler import UpscaleJob, generate_preview

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN_DIR = os.path.join(WORKSPACE_DIR, "bin")
CONFIG_FILE = os.path.join(WORKSPACE_DIR, "config.json")


class PreviewWorker(QThread):
    finished_signal = Signal(bool, str, str, str)  # success, preview_in, preview_out, error_msg

    def __init__(self, file_path: str, model: str):
        super().__init__()
        self.file_path = file_path
        self.model = model

    def run(self):
        try:
            p_in, p_out = generate_preview(self.file_path, self.model)
            self.finished_signal.emit(True, p_in, p_out, "")
        except Exception as e:
            self.finished_signal.emit(False, "", "", str(e))


class VortexMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Vortex AI Video Upscaler")
        self.resize(1340, 880)
        self.setMinimumSize(1080, 720)
        self.setAcceptDrops(True)
        
        # Load config paths
        self.input_dir = os.path.join(WORKSPACE_DIR, "input")
        self.output_dir = os.path.join(WORKSPACE_DIR, "output")
        self.temp_dir = os.path.join(WORKSPACE_DIR, "temp")
        self._load_config()
        
        os.makedirs(self.input_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(self.temp_dir, exist_ok=True)
        
        # Active Job & Queue state
        self.active_job = None
        self.preview_worker = None
        self.batch_queue = []
        self.is_processing_queue = False
        self.metadata_cache = {}
        
        # UI Setup
        self._init_ui()
        self.apply_theme()
        
        # Polling timer for active job stats
        self.poll_timer = QTimer(self)
        self.poll_timer.setInterval(500)
        self.poll_timer.timeout.connect(self._poll_job_status)
        
        # Refresh initial video lists
        self.refresh_video_list()
        self.refresh_output_gallery()

    def _load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    cfg = json.load(f)
                    inp = cfg.get("input_dir", "input")
                    out = cfg.get("output_dir", "output")
                    self.input_dir = inp if os.path.isabs(inp) else os.path.abspath(os.path.join(WORKSPACE_DIR, inp))
                    self.output_dir = out if os.path.isabs(out) else os.path.abspath(os.path.join(WORKSPACE_DIR, out))
            except Exception:
                pass

    def apply_theme(self):
        self.setStyleSheet(DARK_STYLESHEET)

    def _init_ui(self):
        central = QWidget(self)
        central.setObjectName("CentralWidget")
        self.setCentralWidget(central)
        
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(16, 14, 16, 14)
        root_layout.setSpacing(12)
        
        # 1. Header Bar
        root_layout.addWidget(self._create_header_bar())
        
        # 2. Main Studio Splitter (Left Sidebar + Right Work Area)
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(8)
        
        # Left Panel (Controls & Video Picker)
        left_panel = self._create_left_panel()
        splitter.addWidget(left_panel)
        
        # Right Panel (Tabs: Dashboard, Preview, Batch Queue, Gallery)
        right_panel = self._create_right_panel()
        splitter.addWidget(right_panel)
        
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([420, 920])
        
        root_layout.addWidget(splitter, 1)
        
        # 3. Status Bar
        cpu_count = os.cpu_count() or 4
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage(f"🟢 System Ready  •  {cpu_count} CPU Threads Detected  •  NVIDIA Vulkan Acceleration  •  Multi-Worker Engine Active")

    def _create_header_bar(self):
        cpu_count = os.cpu_count() or 4
        header_frame = QFrame()
        header_frame.setObjectName("CardFrame")
        header_frame.setProperty("class", "CardFrame")
        
        layout = QHBoxLayout(header_frame)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(12)
        
        # Logo & Title
        title_box = QHBoxLayout()
        title_box.setSpacing(10)
        
        logo_lbl = QLabel("⚡")
        logo_lbl.setStyleSheet("font-size: 24px;")
        title_box.addWidget(logo_lbl)
        
        titles_layout = QVBoxLayout()
        titles_layout.setSpacing(0)
        
        app_title = QLabel("VORTEX")
        app_title.setStyleSheet("font-size: 18px; font-weight: 900; letter-spacing: 1.5px; color: #ffffff;")
        titles_layout.addWidget(app_title)
        
        app_sub = QLabel("AI VIDEO UPSCALER  •  STUDIO EDITION")
        app_sub.setStyleSheet("font-size: 10px; font-weight: 700; color: #a78bfa; letter-spacing: 0.5px;")
        titles_layout.addWidget(app_sub)
        
        title_box.addLayout(titles_layout)
        layout.addLayout(title_box)
        
        layout.addStretch()
        
        # Hardware badge
        gpu_badge = QLabel(f"  🟢 {cpu_count} CPU Threads  •  NVIDIA Vulkan GPU Accelerated  ")
        gpu_badge.setProperty("class", "BadgeLabel")
        gpu_badge.setStyleSheet("background-color: #142823; color: #34d399; border: 1px solid #059669; border-radius: 12px; padding: 4px 12px; font-weight: 700;")
        layout.addWidget(gpu_badge)
        
        # Folder buttons
        btn_open_in = QPushButton("📥 Open Input Folder")
        btn_open_in.clicked.connect(lambda: self._open_folder_in_explorer(self.input_dir))
        layout.addWidget(btn_open_in)
        
        btn_open_out = QPushButton("📁 Open Output Folder")
        btn_open_out.clicked.connect(lambda: self._open_folder_in_explorer(self.output_dir))
        layout.addWidget(btn_open_out)
        
        return header_frame

    def _create_left_panel(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(12)
        
        # 1. Source Video Selection Card
        source_card = QFrame()
        source_card.setObjectName("CardFrame")
        source_card.setProperty("class", "CardFrame")
        
        source_layout = QVBoxLayout(source_card)
        source_layout.setContentsMargins(14, 14, 14, 14)
        source_layout.setSpacing(10)
        
        source_title = QLabel("1. Source Video File")
        source_title.setProperty("class", "SectionTitle")
        source_layout.addWidget(source_title)
        
        # Picker Row
        picker_row = QHBoxLayout()
        picker_row.setSpacing(6)
        
        self.video_combo = QComboBox()
        self.video_combo.currentIndexChanged.connect(self._on_video_selected)
        picker_row.addWidget(self.video_combo, 1)
        
        self.btn_refresh = QPushButton("🔄")
        self.btn_refresh.setToolTip("Rescan input folder")
        self.btn_refresh.setFixedWidth(36)
        self.btn_refresh.clicked.connect(self.refresh_video_list)
        picker_row.addWidget(self.btn_refresh)
        
        self.btn_browse = QPushButton("📂 Browse...")
        self.btn_browse.clicked.connect(self._browse_video_file)
        picker_row.addWidget(self.btn_browse)
        
        source_layout.addLayout(picker_row)
        
        # Video Metadata Card
        self.metadata_card = VideoMetadataCard()
        source_layout.addWidget(self.metadata_card)
        
        layout.addWidget(source_card)
        
        # 2. AI & Quality Settings Card
        settings_card = QFrame()
        settings_card.setObjectName("CardFrame")
        settings_card.setProperty("class", "CardFrame")
        
        settings_layout = QVBoxLayout(settings_card)
        settings_layout.setContentsMargins(14, 14, 14, 14)
        settings_layout.setSpacing(12)
        
        settings_title = QLabel("2. AI & Quality Profile")
        settings_title.setProperty("class", "SectionTitle")
        settings_layout.addWidget(settings_title)
        
        # Preset buttons
        preset_lbl = QLabel("Quality Preset")
        preset_lbl.setProperty("class", "MutedLabel")
        settings_layout.addWidget(preset_lbl)
        
        preset_btn_layout = QHBoxLayout()
        preset_btn_layout.setSpacing(6)
        self.preset_group = QButtonGroup(self)
        
        self.btn_preset_1080 = QPushButton("1080p Super")
        self.btn_preset_1080.setProperty("class", "PresetBtn")
        self.btn_preset_1080.setCheckable(True)
        self.btn_preset_1080.setChecked(True)
        self.preset_group.addButton(self.btn_preset_1080)
        preset_btn_layout.addWidget(self.btn_preset_1080)
        
        self.btn_preset_fluid = QPushButton("Fluid 60fps")
        self.btn_preset_fluid.setProperty("class", "PresetBtn")
        self.btn_preset_fluid.setCheckable(True)
        self.preset_group.addButton(self.btn_preset_fluid)
        preset_btn_layout.addWidget(self.btn_preset_fluid)
        
        self.btn_preset_720 = QPushButton("720p Fast")
        self.btn_preset_720.setProperty("class", "PresetBtn")
        self.btn_preset_720.setCheckable(True)
        self.preset_group.addButton(self.btn_preset_720)
        preset_btn_layout.addWidget(self.btn_preset_720)
        
        self.preset_group.buttonClicked.connect(self._on_preset_clicked)
        settings_layout.addLayout(preset_btn_layout)
        
        # AI Model
        model_lbl = QLabel("Upscaling AI Model")
        model_lbl.setProperty("class", "MutedLabel")
        settings_layout.addWidget(model_lbl)
        
        self.combo_model = QComboBox()
        self.combo_model.addItem("Real-ESRGAN Video v3 (Ultra Fast - Recommended)", "realesr-animevideov3")
        self.combo_model.addItem("Real-ESRGAN x4+ (General Video - High Fidelity)", "realesrgan-x4plus")
        self.combo_model.addItem("Real-ESRGAN x4+ Anime (Cartoons & Hand-drawn)", "realesrgan-x4plus-anime")
        settings_layout.addWidget(self.combo_model)
        
        # Target Resolution
        res_lbl = QLabel("Target Resolution")
        res_lbl.setProperty("class", "MutedLabel")
        settings_layout.addWidget(res_lbl)
        
        self.combo_res = QComboBox()
        self.combo_res.addItem("1080p (Full HD - Recommended)", "1080p")
        self.combo_res.addItem("720p (HD - Faster Processing)", "720p")
        self.combo_res.addItem("4K (Ultra HD - Maximum Detail)", "4K")
        settings_layout.addWidget(self.combo_res)
        
        # Deinterlacing Mode
        deint_lbl = QLabel("Deinterlacing Mode (DVD Scanline Fix)")
        deint_lbl.setProperty("class", "MutedLabel")
        settings_layout.addWidget(deint_lbl)
        
        self.combo_deint = QComboBox()
        self.combo_deint.addItem("Standard (Deinterlaced Original Framerate)", "standard")
        self.combo_deint.addItem("Fluid Motion (Double Framerate e.g. 60 FPS)", "fluid")
        settings_layout.addWidget(self.combo_deint)
        
        # Aspect Ratio
        aspect_lbl = QLabel("Display Aspect Ratio")
        aspect_lbl.setProperty("class", "MutedLabel")
        settings_layout.addWidget(aspect_lbl)
        
        self.combo_aspect = QComboBox()
        self.combo_aspect.addItem("Auto (Auto-detect 16:9 or 4:3)", "auto")
        self.combo_aspect.addItem("Force 16:9 Widescreen (1920x1080)", "16:9")
        self.combo_aspect.addItem("Force 4:3 Standard (1440x1080)", "4:3")
        settings_layout.addWidget(self.combo_aspect)
        
        # Audio Handling
        audio_lbl = QLabel("Audio Stream Handling")
        audio_lbl.setProperty("class", "MutedLabel")
        settings_layout.addWidget(audio_lbl)
        
        self.combo_audio = QComboBox()
        self.combo_audio.addItem("Lossless Copy (Preserve Dolby Digital / DTS)", "copy")
        self.combo_audio.addItem("Transcode to AAC Stereo (Universal Playback)", "aac")
        settings_layout.addWidget(self.combo_audio)

        # Acceleration Engine (TensorRT / DirectML FP16 vs Vulkan)
        engine_lbl = QLabel("AI Acceleration Backend")
        engine_lbl.setProperty("class", "MutedLabel")
        settings_layout.addWidget(engine_lbl)
        
        self.combo_engine = QComboBox()
        self.combo_engine.addItem("🚀 TensorRT / DirectML FP16 (Zero-Disk RAM Pipe - Ultra Fast)", "tensorrt")
        self.combo_engine.addItem("⚡ Vulkan NCNN (Multi-Worker)", "vulkan")
        settings_layout.addWidget(self.combo_engine)

        # Video Encoder (NVENC GPU vs CPU)
        encoder_lbl = QLabel("Video Encoder")
        encoder_lbl.setProperty("class", "MutedLabel")
        settings_layout.addWidget(encoder_lbl)
        
        self.combo_encoder = QComboBox()
        self.combo_encoder.addItem("⚡ NVIDIA NVENC GPU Hardware Encoder (Fastest - 0% CPU)", "nvenc")
        self.combo_encoder.addItem("💻 CPU x264 (Software Encoder)", "cpu")
        settings_layout.addWidget(self.combo_encoder)

        # Parallel Worker Streams (Multi-Core / GPU)
        cpu_count = os.cpu_count() or 4
        workers_lbl = QLabel(f"Parallel Worker Streams ({cpu_count} CPU Threads Detected)")
        workers_lbl.setProperty("class", "MutedLabel")
        settings_layout.addWidget(workers_lbl)
        
        workers_row = QHBoxLayout()
        self.spin_workers = QSpinBox()
        self.spin_workers.setRange(1, min(16, cpu_count))
        default_workers = 4 if cpu_count >= 12 else (3 if cpu_count >= 8 else 2)
        self.spin_workers.setValue(default_workers)
        workers_row.addWidget(self.spin_workers)
        
        self.workers_hint = QLabel(f"⚡ Runs {default_workers} parallel GPU/CPU streams")
        self.workers_hint.setStyleSheet("color: #a78bfa; font-size: 11px; font-weight: 600;")
        self.spin_workers.valueChanged.connect(lambda v: self.workers_hint.setText(f"⚡ Runs {v} parallel GPU/CPU streams"))
        workers_row.addWidget(self.workers_hint, 1)
        settings_layout.addLayout(workers_row)
        
        layout.addWidget(settings_card)
        
        # 3. Action Buttons
        actions_card = QFrame()
        actions_card.setObjectName("CardFrame")
        actions_card.setProperty("class", "CardFrame")
        
        act_layout = QVBoxLayout(actions_card)
        act_layout.setContentsMargins(14, 14, 14, 14)
        act_layout.setSpacing(10)
        
        self.btn_preview = QPushButton("👁️ Generate Quality Preview")
        self.btn_preview.setProperty("class", "SecondaryBtn")
        self.btn_preview.clicked.connect(self._start_preview_generation)
        act_layout.addWidget(self.btn_preview)
        
        self.btn_start = QPushButton("⚡ Start Upscale Process")
        self.btn_start.setProperty("class", "PrimaryBtn")
        self.btn_start.clicked.connect(self._start_upscale_job)
        act_layout.addWidget(self.btn_start)
        
        self.btn_add_queue = QPushButton("➕ Add to Batch Queue")
        self.btn_add_queue.clicked.connect(self._add_current_to_queue)
        act_layout.addWidget(self.btn_add_queue)
        
        layout.addWidget(actions_card)
        layout.addStretch()
        
        scroll.setWidget(panel)
        return scroll

    def _create_right_panel(self):
        self.tab_widget = QTabWidget()
        
        # Tab 1: Dashboard & Progress
        self.tab_dashboard = self._create_dashboard_tab()
        self.tab_widget.addTab(self.tab_dashboard, "📊 Dashboard & Progress")
        
        # Tab 2: Before / After Preview
        self.preview_widget = PreviewContainerWidget()
        self.tab_widget.addTab(self.preview_widget, "🔍 Before / After Preview")
        
        # Tab 3: Batch Queue
        self.tab_queue = self._create_queue_tab()
        self.tab_widget.addTab(self.tab_queue, "📋 Batch Queue")
        
        # Tab 4: Output Gallery
        self.tab_gallery = self._create_gallery_tab()
        self.tab_widget.addTab(self.tab_gallery, "🎬 Output Gallery")
        
        return self.tab_widget

    def _create_dashboard_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)
        
        # Top KPI & Progress section
        stats_frame = QFrame()
        stats_frame.setObjectName("CardFrame")
        stats_frame.setProperty("class", "CardFrame")
        
        stats_layout = QHBoxLayout(stats_frame)
        stats_layout.setContentsMargins(16, 16, 16, 16)
        stats_layout.setSpacing(20)
        
        # Circular progress meter
        self.circle_progress = CircularProgressWidget()
        stats_layout.addWidget(self.circle_progress)
        
        # Stats KPI Cards Grid
        kpi_container = QWidget()
        kpi_grid = QGridLayout(kpi_container)
        kpi_grid.setContentsMargins(0, 0, 0, 0)
        kpi_grid.setSpacing(10)
        
        self.stat_speed = StatBox("Upscaling Speed", "0.00 FPS", "#38bdf8")
        kpi_grid.addWidget(self.stat_speed, 0, 0)
        
        self.stat_elapsed = StatBox("Elapsed Time", "00:00:00", "#e2e8f0")
        kpi_grid.addWidget(self.stat_elapsed, 0, 1)
        
        self.stat_eta = StatBox("Estimated ETA", "00:00:00", "#a78bfa")
        kpi_grid.addWidget(self.stat_eta, 1, 0)
        
        self.stat_frames = StatBox("Frames Processing", "0 / 0", "#34d399")
        kpi_grid.addWidget(self.stat_frames, 1, 1)
        
        stats_layout.addWidget(kpi_container, 1)
        layout.addWidget(stats_frame)
        
        # Linear Progress Bar & Control Buttons Row
        ctrl_frame = QFrame()
        ctrl_frame.setObjectName("CardFrame")
        ctrl_frame.setProperty("class", "CardFrame")
        
        ctrl_layout = QVBoxLayout(ctrl_frame)
        ctrl_layout.setContentsMargins(14, 12, 14, 12)
        ctrl_layout.setSpacing(10)
        
        self.linear_progress = QProgressBar()
        self.linear_progress.setRange(0, 1000)
        self.linear_progress.setValue(0)
        ctrl_layout.addWidget(self.linear_progress)
        
        btns_row = QHBoxLayout()
        btns_row.setSpacing(10)
        
        self.active_file_lbl = QLabel("Active Video: None")
        self.active_file_lbl.setStyleSheet("font-weight: 700; color: #cbd5e1;")
        btns_row.addWidget(self.active_file_lbl, 1)
        
        self.btn_pause = QPushButton("⏸️ Pause Upscale")
        self.btn_pause.setProperty("class", "PauseBtn")
        self.btn_pause.clicked.connect(self._pause_upscale_job)
        self.btn_pause.setEnabled(False)
        btns_row.addWidget(self.btn_pause)
        
        self.btn_resume = QPushButton("▶️ Resume Upscale")
        self.btn_resume.setProperty("class", "ResumeBtn")
        self.btn_resume.clicked.connect(self._resume_upscale_job)
        self.btn_resume.setEnabled(False)
        btns_row.addWidget(self.btn_resume)
        
        self.btn_stop = QPushButton("⏹️ Stop Job")
        self.btn_stop.setProperty("class", "StopBtn")
        self.btn_stop.clicked.connect(self._stop_upscale_job)
        self.btn_stop.setEnabled(False)
        btns_row.addWidget(self.btn_stop)
        
        ctrl_layout.addLayout(btns_row)
        layout.addWidget(ctrl_frame)
        
        # Real-time Live Log Console
        self.console = LogConsoleWidget()
        layout.addWidget(self.console, 1)
        
        return tab

    def _create_queue_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)
        
        # Toolbar
        tb_layout = QHBoxLayout()
        
        tb_title = QLabel("📋 Sequential Batch Queue")
        tb_title.setProperty("class", "CardHeader")
        tb_layout.addWidget(tb_title)
        
        tb_layout.addStretch()
        
        self.btn_start_queue = QPushButton("▶️ Process Batch Queue")
        self.btn_start_queue.setProperty("class", "PrimaryBtn")
        self.btn_start_queue.clicked.connect(self._start_batch_queue_processing)
        tb_layout.addWidget(self.btn_start_queue)
        
        self.btn_remove_queue = QPushButton("Remove Selected")
        self.btn_remove_queue.clicked.connect(self._remove_selected_from_queue)
        tb_layout.addWidget(self.btn_remove_queue)
        
        self.btn_clear_queue = QPushButton("Clear All")
        self.btn_clear_queue.clicked.connect(self._clear_queue)
        tb_layout.addWidget(self.btn_clear_queue)
        
        layout.addLayout(tb_layout)
        
        # Table
        self.queue_table = QTableWidget()
        self.queue_table.setColumnCount(6)
        self.queue_table.setHorizontalHeaderLabels(["Filename", "Resolution", "Model", "Framerate", "Status", "Size"])
        self.queue_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for col in range(1, 6):
            self.queue_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self.queue_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.queue_table, 1)
        
        return tab

    def _create_gallery_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)
        
        # Header
        hdr = QHBoxLayout()
        title = QLabel("🎉 Completed Upscaled Videos")
        title.setProperty("class", "CardHeader")
        hdr.addWidget(title)
        
        hdr.addStretch()
        
        btn_refresh_gallery = QPushButton("🔄 Refresh Gallery")
        btn_refresh_gallery.clicked.connect(self.refresh_output_gallery)
        hdr.addWidget(btn_refresh_gallery)
        
        layout.addLayout(hdr)
        
        # Scroll area with gallery cards
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        
        self.gallery_container = QWidget()
        self.gallery_layout = QVBoxLayout(self.gallery_container)
        self.gallery_layout.setContentsMargins(0, 0, 0, 0)
        self.gallery_layout.setSpacing(8)
        self.gallery_layout.addStretch()
        
        scroll.setWidget(self.gallery_container)
        layout.addWidget(scroll, 1)
        
        return tab

    # ==========================================
    # Logic & Event Handlers
    # ==========================================
    def refresh_video_list(self):
        """Scans input directory and populates dropdown."""
        current = self.video_combo.currentText()
        self.video_combo.blockSignals(True)
        self.video_combo.clear()
        
        video_exts = (".vob", ".mkv", ".mp4", ".avi", ".mov", ".mpg", ".mpeg", ".ts")
        files = []
        if os.path.exists(self.input_dir):
            for f in sorted(os.listdir(self.input_dir)):
                if f.lower().endswith(video_exts):
                    files.append(f)
                    
        if not files:
            self.video_combo.addItem("No video files found in input/ folder", "")
            self.metadata_card.update_metadata(None)
        else:
            for f in files:
                full_path = os.path.join(self.input_dir, f)
                self.video_combo.addItem(f, full_path)
                
        self.video_combo.blockSignals(False)
        
        # Reselect if previously selected
        idx = self.video_combo.findText(current)
        if idx >= 0:
            self.video_combo.setCurrentIndex(idx)
        elif self.video_combo.count() > 0 and self.video_combo.itemData(0):
            self.video_combo.setCurrentIndex(0)
            
        self._on_video_selected()

    def _browse_video_file(self):
        """Open native Windows file dialog to pick any video file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Video File to Upscale",
            self.input_dir,
            "Video Files (*.vob *.mkv *.mp4 *.avi *.mov *.mpg *.mpeg *.ts);;All Files (*.*)"
        )
        if file_path:
            # Check if file is already in input dir, if not copy or use directly
            filename = os.path.basename(file_path)
            idx = self.video_combo.findText(filename)
            if idx >= 0:
                self.video_combo.setCurrentIndex(idx)
            else:
                self.video_combo.insertItem(0, filename, file_path)
                self.video_combo.setCurrentIndex(0)
            self._on_video_selected()

    def _on_video_selected(self):
        """Handles video selection change and reads metadata."""
        file_path = self.video_combo.currentData()
        if not file_path or not os.path.exists(file_path):
            self.metadata_card.update_metadata(None)
            self.btn_preview.setEnabled(False)
            self.btn_start.setEnabled(False)
            self.btn_add_queue.setEnabled(False)
            return
            
        self.btn_preview.setEnabled(True)
        self.btn_start.setEnabled(True)
        self.btn_add_queue.setEnabled(True)
        
        # Check cache or analyze
        filename = os.path.basename(file_path)
        size_mb = round(os.path.getsize(file_path) / (1024 * 1024), 1)
        meta = self.metadata_cache.get(filename)
        
        if not meta or meta.get("size_mb") != size_mb:
            try:
                dummy_job = UpscaleJob(file_path, "", {})
                meta = dummy_job.get_metadata()
                meta["size_mb"] = size_mb
                self.metadata_cache[filename] = meta
            except Exception as e:
                meta = {"duration": 0, "framerate": 29.97, "width": 720, "height": 480, "total_frames": 0, "size_mb": size_mb}
                
        self.metadata_card.update_metadata(meta)

    def _on_preset_clicked(self, button):
        """Sets combo boxes according to selected quality preset."""
        if button == self.btn_preset_1080:
            self.combo_res.setCurrentIndex(0)  # 1080p
            self.combo_deint.setCurrentIndex(0)  # standard
            self.combo_model.setCurrentIndex(0)  # animevideov3 / fast
        elif button == self.btn_preset_fluid:
            self.combo_res.setCurrentIndex(0)  # 1080p
            self.combo_deint.setCurrentIndex(1)  # fluid 60fps
            self.combo_model.setCurrentIndex(0)  # animevideov3
        elif button == self.btn_preset_720:
            self.combo_res.setCurrentIndex(1)  # 720p
            self.combo_deint.setCurrentIndex(0)  # standard
            self.combo_model.setCurrentIndex(0)

    def _get_current_settings(self):
        return {
            "model": self.combo_model.currentData(),
            "resolution": self.combo_res.currentData(),
            "framerate_mode": self.combo_deint.currentData(),
            "aspect_ratio": self.combo_aspect.currentData(),
            "audio_mode": self.combo_audio.currentData(),
            "engine": self.combo_engine.currentData(),
            "encoder": self.combo_encoder.currentData(),
            "parallel_workers": self.spin_workers.value()
        }

    # ==========================================
    # Preview Generation
    # ==========================================
    def _start_preview_generation(self):
        file_path = self.video_combo.currentData()
        if not file_path or not os.path.exists(file_path):
            QMessageBox.warning(self, "No Video", "Please select a valid video file first.")
            return
            
        model = self.combo_model.currentData()
        self.btn_preview.setEnabled(False)
        self.btn_preview.setText("⏳ Generating Preview...")
        self.status_bar.showMessage("Generating high-quality frame preview with Real-ESRGAN...")
        
        self.preview_worker = PreviewWorker(file_path, model)
        self.preview_worker.finished_signal.connect(self._on_preview_finished)
        self.preview_worker.start()

    def _on_preview_finished(self, success: bool, preview_in: str, preview_out: str, error_msg: str):
        self.btn_preview.setEnabled(True)
        self.btn_preview.setText("👁️ Generate Quality Preview")
        
        if success:
            loaded = self.preview_widget.load_images(preview_in, preview_out)
            if loaded:
                self.tab_widget.setCurrentIndex(1)  # Switch to preview tab
                self.status_bar.showMessage("✅ Preview generated! Drag the slider to compare original vs AI upscaled frame.")
        else:
            QMessageBox.critical(self, "Preview Failed", f"Failed to generate preview:\n{error_msg}")
            self.status_bar.showMessage("❌ Preview generation failed.")

    # ==========================================
    # Upscale Job Execution
    # ==========================================
    def _start_upscale_job(self):
        file_path = self.video_combo.currentData()
        if not file_path or not os.path.exists(file_path):
            QMessageBox.warning(self, "No Video", "Please select a valid video file to upscale.")
            return
            
        if self.active_job and self.active_job.status in ["running", "paused"]:
            QMessageBox.warning(self, "Job Active", "An upscaling job is already running.")
            return
            
        settings = self._get_current_settings()
        
        filename = os.path.basename(file_path)
        base_name, _ = os.path.splitext(filename)
        output_filename = f"{base_name}_upscaled_{settings['resolution']}.mp4"
        output_path = os.path.join(self.output_dir, output_filename)
        
        self.active_job = UpscaleJob(file_path, output_path, settings)
        self.active_file_lbl.setText(f"Active Video: {filename} ➔ {output_filename}")
        
        # Switch to dashboard tab
        self.tab_widget.setCurrentIndex(0)
        self.console.clear_logs()
        self.console.append_log(f"[*] Initializing Vortex AI pipeline for: {filename}")
        self.console.append_log(f"[*] Settings: Model={settings['model']}, Res={settings['resolution']}, Deint={settings['framerate_mode']}")
        
        success = self.active_job.start()
        if success:
            self.poll_timer.start()
            self._update_controls_for_state("running")
            self.status_bar.showMessage(f"⚡ Upscaling {filename}...")
        else:
            QMessageBox.critical(self, "Start Failed", "Failed to launch the upscaler pipeline.")

    def _poll_job_status(self):
        if not self.active_job:
            self.poll_timer.stop()
            return
            
        status = self.active_job.get_status_dict()
        state = status["status"]
        prog = status["progress"]
        
        # Update progress meter
        if state == "running":
            self.circle_progress.set_progress(prog, "Running", "#8b5cf6")
        elif state == "paused":
            self.circle_progress.set_progress(prog, "Paused", "#fbbf24")
        elif state == "completed":
            self.circle_progress.set_progress(100.0, "Done", "#34d399")
        elif state == "failed":
            self.circle_progress.set_progress(prog, "Failed", "#f87171")
        elif state == "canceled":
            self.circle_progress.set_progress(prog, "Canceled", "#94a3b8")
            
        self.linear_progress.setValue(int(prog * 10))
        
        # Update stats
        self.stat_speed.set_value(f"{status['fps']:.2f} FPS")
        
        el_sec = status["elapsed_time"]
        m, s = divmod(el_sec, 60)
        h, m = divmod(m, 60)
        self.stat_elapsed.set_value(f"{h:02d}:{m:02d}:{s:02d}")
        
        eta_sec = status["eta"]
        m, s = divmod(eta_sec, 60)
        h, m = divmod(m, 60)
        self.stat_eta.set_value(f"{h:02d}:{m:02d}:{s:02d}")
        
        self.stat_frames.set_value(f"{status['current_frame']:,} / {status['total_frames']:,}")
        
        # Synchronize logs
        for line in status.get("logs", []):
            if line not in self.console.text_edit.toPlainText():
                self.console.append_log(line)
                
        # Check completion
        if state in ["completed", "failed", "canceled"]:
            self.poll_timer.stop()
            self._update_controls_for_state(state)
            self.refresh_output_gallery()
            
            if state == "completed":
                self.status_bar.showMessage("🎉 Upscaling finished successfully!")
                # Process next queue item if in batch mode
                if self.is_processing_queue:
                    self._process_next_in_queue()
            elif state == "failed":
                self.status_bar.showMessage(f"❌ Upscaling failed: {status.get('error_message')}")
                self.is_processing_queue = False
            elif state == "canceled":
                self.status_bar.showMessage("⏹️ Upscale job stopped.")
                self.is_processing_queue = False

    def _pause_upscale_job(self):
        if self.active_job:
            self.active_job.pause()
            self._update_controls_for_state("paused")

    def _resume_upscale_job(self):
        if self.active_job:
            self.active_job.resume()
            self._update_controls_for_state("running")

    def _stop_upscale_job(self):
        if self.active_job:
            reply = QMessageBox.question(
                self, "Stop Upscaling",
                "Are you sure you want to stop the active upscaling process?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                self.active_job.stop()
                self._update_controls_for_state("canceled")

    def _update_controls_for_state(self, state: str):
        if state == "running":
            self.btn_start.setEnabled(False)
            self.btn_pause.setEnabled(True)
            self.btn_resume.setEnabled(False)
            self.btn_stop.setEnabled(True)
        elif state == "paused":
            self.btn_start.setEnabled(False)
            self.btn_pause.setEnabled(False)
            self.btn_resume.setEnabled(True)
            self.btn_stop.setEnabled(True)
        else:  # idle, completed, failed, canceled
            self.btn_start.setEnabled(True)
            self.btn_pause.setEnabled(False)
            self.btn_resume.setEnabled(False)
            self.btn_stop.setEnabled(False)

    # ==========================================
    # Batch Queue Management
    # ==========================================
    def _add_current_to_queue(self):
        file_path = self.video_combo.currentData()
        if not file_path or not os.path.exists(file_path):
            QMessageBox.warning(self, "No Video", "Please select a valid video file first.")
            return
            
        settings = self._get_current_settings()
        filename = os.path.basename(file_path)
        size_bytes = os.path.getsize(file_path)
        size_mb = f"{size_bytes / (1024*1024):.1f} MB"
        
        item = {
            "path": file_path,
            "filename": filename,
            "settings": settings,
            "status": "Pending",
            "size": size_mb
        }
        self.batch_queue.append(item)
        self._refresh_queue_table()
        self.status_bar.showMessage(f"➕ Added {filename} to batch queue.")

    def _refresh_queue_table(self):
        self.queue_table.setRowCount(len(self.batch_queue))
        for r, item in enumerate(self.batch_queue):
            self.queue_table.setItem(r, 0, QTableWidgetItem(item["filename"]))
            self.queue_table.setItem(r, 1, QTableWidgetItem(item["settings"]["resolution"]))
            self.queue_table.setItem(r, 2, QTableWidgetItem(item["settings"]["model"]))
            self.queue_table.setItem(r, 3, QTableWidgetItem(item["settings"]["framerate_mode"]))
            
            st_item = QTableWidgetItem(item["status"])
            if item["status"] == "Completed":
                st_item.setForeground(QColor("#34d399"))
            elif item["status"] == "Processing":
                st_item.setForeground(QColor("#38bdf8"))
            elif item["status"] == "Failed":
                st_item.setForeground(QColor("#f87171"))
            self.queue_table.setItem(r, 4, st_item)
            
            self.queue_table.setItem(r, 5, QTableWidgetItem(item["size"]))

    def _remove_selected_from_queue(self):
        selected = self.queue_table.selectionModel().selectedRows()
        if not selected:
            return
        rows = sorted([s.row() for s in selected], reverse=True)
        for r in rows:
            if r < len(self.batch_queue):
                del self.batch_queue[r]
        self._refresh_queue_table()

    def _clear_queue(self):
        self.batch_queue.clear()
        self._refresh_queue_table()

    def _start_batch_queue_processing(self):
        if not self.batch_queue:
            QMessageBox.information(self, "Queue Empty", "Batch queue is empty. Add videos first.")
            return
        self.is_processing_queue = True
        self._process_next_in_queue()

    def _process_next_in_queue(self):
        # Find first pending item
        next_item = None
        for item in self.batch_queue:
            if item["status"] == "Pending":
                next_item = item
                break
                
        if not next_item:
            self.is_processing_queue = False
            QMessageBox.information(self, "Queue Complete", "All batch jobs have completed!")
            return
            
        next_item["status"] = "Processing"
        self._refresh_queue_table()
        
        file_path = next_item["path"]
        settings = next_item["settings"]
        base_name, _ = os.path.splitext(next_item["filename"])
        output_filename = f"{base_name}_upscaled_{settings['resolution']}.mp4"
        output_path = os.path.join(self.output_dir, output_filename)
        
        self.active_job = UpscaleJob(file_path, output_path, settings)
        self.active_file_lbl.setText(f"Active Video: {next_item['filename']} ➔ {output_filename}")
        self.tab_widget.setCurrentIndex(0)
        self.console.clear_logs()
        
        self.active_job.start()
        self.poll_timer.start()
        self._update_controls_for_state("running")

    # ==========================================
    # Output Gallery Management
    # ==========================================
    def refresh_output_gallery(self):
        # Clear existing cards
        while self.gallery_layout.count() > 1:
            child = self.gallery_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
                
        video_exts = (".mp4", ".mkv", ".mov")
        files = []
        if os.path.exists(self.output_dir):
            for f in sorted(os.listdir(self.output_dir), reverse=True):
                if f.lower().endswith(video_exts):
                    files.append(os.path.join(self.output_dir, f))
                    
        if not files:
            empty_lbl = QLabel("No upscaled videos found in your output directory yet.\nRun an upscaling job to fill this gallery!")
            empty_lbl.setStyleSheet("color: #64748b; font-size: 14px; padding: 40px;")
            empty_lbl.setAlignment(Qt.AlignCenter)
            self.gallery_layout.insertWidget(0, empty_lbl)
        else:
            for f_path in files:
                card = OutputVideoCard(f_path)
                card.play_requested.connect(self._play_video_file)
                card.reveal_requested.connect(self._reveal_file_in_explorer)
                card.delete_requested.connect(self._delete_output_video)
                self.gallery_layout.insertWidget(self.gallery_layout.count() - 1, card)

    def _play_video_file(self, file_path: str):
        if os.path.exists(file_path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(file_path))

    def _reveal_file_in_explorer(self, file_path: str):
        if os.path.exists(file_path):
            subprocess.Popen(f'explorer /select,"{os.path.abspath(file_path)}"')

    def _delete_output_video(self, file_path: str):
        filename = os.path.basename(file_path)
        reply = QMessageBox.question(
            self, "Delete Video",
            f"Are you sure you want to delete '{filename}'?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                os.remove(file_path)
                self.refresh_output_gallery()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to delete file: {e}")

    def _open_folder_in_explorer(self, folder_path: str):
        if os.path.exists(folder_path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder_path))

    # ==========================================
    # Drag and Drop Support
    # ==========================================
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if os.path.isfile(file_path):
                filename = os.path.basename(file_path)
                self.video_combo.insertItem(0, filename, file_path)
                self.video_combo.setCurrentIndex(0)
                self._on_video_selected()
                break
