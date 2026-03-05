import os
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QTabWidget, QFileDialog, QPushButton,
    QLabel, QMessageBox, QApplication
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QDragEnterEvent, QDropEvent

from app.video_player import VideoPlayerWidget
from app.clip_manager import ClipManagerWidget
from app.clip_editor import ClipEditorWidget
from app.subtitle_editor import SubtitleEditorWidget
from app.music_manager import MusicManagerWidget
from app.export_dashboard import ExportDashboardWidget
from app.tiktok_preview import TikTokPreviewWidget
from app.styles import DARK_THEME
from app.utils import get_video_info


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._video_path = None
        self._video_info = None
        self.setWindowTitle("Movie Clip Editor — TikTok Clip Maker")
        self.setMinimumSize(1280, 800)
        self.resize(1440, 900)
        self.setAcceptDrops(True)
        self.setStyleSheet(DARK_THEME)
        self._init_ui()
        self._connect_signals()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(8)

        # Top bar with import button and video info
        top_bar = QHBoxLayout()
        top_bar.setSpacing(12)

        self.import_btn = QPushButton("📂 Import Movie")
        self.import_btn.setObjectName("accent")
        self.import_btn.setMinimumHeight(38)
        self.import_btn.setMinimumWidth(160)
        self.import_btn.clicked.connect(self._import_video)
        top_bar.addWidget(self.import_btn)

        self.video_info_label = QLabel("No movie loaded. Import or drag-and-drop a video file.")
        self.video_info_label.setStyleSheet("color: #888; font-size: 13px; background: transparent;")
        self.video_info_label.setWordWrap(True)
        top_bar.addWidget(self.video_info_label, 1)

        main_layout.addLayout(top_bar)

        # Main splitter: left sidebar | center content
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left sidebar: clip list
        self.clip_manager = ClipManagerWidget()
        self.clip_manager.setMinimumWidth(220)
        self.clip_manager.setMaximumWidth(350)
        self.main_splitter.addWidget(self.clip_manager)

        # Center: video player + tabs
        center_widget = QWidget()
        center_layout = QVBoxLayout(center_widget)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(8)

        # Video player + TikTok preview side by side
        player_row = QHBoxLayout()
        player_row.setSpacing(8)

        self.video_player = VideoPlayerWidget()
        player_row.addWidget(self.video_player, 1)

        self.tiktok_preview = TikTokPreviewWidget()
        player_row.addWidget(self.tiktok_preview)

        center_layout.addLayout(player_row, 3)

        # Tabs below player
        self.tabs = QTabWidget()

        # Tab 1: Clip Settings
        self.clip_editor = ClipEditorWidget()
        self.tabs.addTab(self.clip_editor, "⚙️ Clip Settings")

        # Tab 2: Subtitles
        self.subtitle_editor = SubtitleEditorWidget()
        self.tabs.addTab(self.subtitle_editor, "💬 Subtitles")

        # Tab 3: Music
        self.music_manager = MusicManagerWidget()
        self.tabs.addTab(self.music_manager, "🎵 Music")

        # Tab 4: Export
        self.export_dashboard = ExportDashboardWidget()
        self.tabs.addTab(self.export_dashboard, "📤 Export")

        center_layout.addWidget(self.tabs, 2)

        self.main_splitter.addWidget(center_widget)
        self.main_splitter.setSizes([250, 1000])
        self.main_splitter.setStretchFactor(0, 0)
        self.main_splitter.setStretchFactor(1, 1)

        main_layout.addWidget(self.main_splitter, 1)

    def _connect_signals(self):
        # Clip selection -> update editors
        self.clip_manager.clip_selected.connect(self._on_clip_selected)
        self.clip_manager.clip_removed.connect(self._on_clip_removed)

        # Clip editor updates -> refresh clip list display
        self.clip_editor.clip_updated.connect(self._on_clip_updated)
        self.clip_editor.preview_clip.connect(self._on_preview_clip)
        self.clip_editor.preview_full.connect(self._on_preview_full)

        # Music assigned -> update clip editor display
        self.music_manager.music_assigned.connect(self._on_music_assigned)

        # Subtitle updates -> refresh preview
        self.subtitle_editor.subtitles_updated.connect(self._on_subtitles_updated)

        # Clip editor updates -> refresh tiktok preview
        self.clip_editor.clip_updated.connect(self._on_clip_updated_preview)

        # Video duration loaded
        self.video_player.duration_loaded.connect(self._on_duration_loaded)

    def _import_video(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self, "Select Movie File", "",
            "Video Files (*.mp4 *.mkv *.avi *.mov *.wmv *.flv *.webm *.m4v *.ts);;All Files (*)"
        )
        if filepath:
            self._load_video(filepath)

    def _load_video(self, filepath):
        if not os.path.isfile(filepath):
            QMessageBox.warning(self, "Error", f"File not found:\n{filepath}")
            return

        self._video_path = filepath
        self._video_info = get_video_info(filepath)

        self.video_player.load_video(filepath)
        self.subtitle_editor.set_video_path(filepath)
        self.tiktok_preview.set_video_path(filepath)

        duration = self._video_info.get("duration", 0)
        w = self._video_info.get("width", 0)
        h = self._video_info.get("height", 0)
        name = os.path.basename(filepath)

        self.video_info_label.setText(
            f"🎬 {name}  |  {w}×{h}  |  "
            f"{int(duration // 60)}m {int(duration % 60)}s"
        )
        self.video_info_label.setStyleSheet("color: #4ecca3; font-size: 13px; background: transparent;")

        self.export_dashboard.set_data(filepath, self.clip_manager.clips)

    def _on_duration_loaded(self, duration):
        if self._video_info:
            self._video_info["duration"] = duration

    def _on_clip_selected(self, clip):
        self.clip_editor.set_clip(clip)
        self.subtitle_editor.set_clip(clip)
        self.music_manager.set_clip(clip)
        self.tiktok_preview.set_clip(clip)

    def _on_clip_removed(self, clip):
        self.clip_editor.set_clip(None)
        self.subtitle_editor.set_clip(None)
        self.music_manager.set_clip(None)
        self.tiktok_preview.set_clip(None)
        self.export_dashboard.set_data(self._video_path, self.clip_manager.clips)

    def _on_clip_updated(self, clip):
        self.clip_manager.update_clip_display(clip)
        self.export_dashboard.set_data(self._video_path, self.clip_manager.clips)

    def _on_preview_clip(self, clip):
        if self._video_path:
            self.video_player.set_clip_range(clip.start_time, clip.end_time)
            self.video_player.seek_to(clip.start_time)
            self.video_player.play()

    def _on_preview_full(self):
        if self._video_path:
            self.video_player.clear_clip_range()
            self.video_player.seek_to(0)
            self.video_player.play()

    def _on_clip_updated_preview(self, clip):
        self.tiktok_preview.set_clip(clip)

    def _on_subtitles_updated(self, clip):
        self.tiktok_preview.set_clip(clip)

    def _on_music_assigned(self, path, clip):
        # Refresh clip editor to show music assignment
        if self.clip_editor._current_clip and self.clip_editor._current_clip.id == clip.id:
            self.clip_editor.set_clip(clip)

    # --- Drag and Drop video ---
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            ext = os.path.splitext(path)[1].lower()
            video_exts = {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".ts"}
            if ext in video_exts:
                self._load_video(path)
                return

    def closeEvent(self, event):
        self.video_player.cleanup()
        super().closeEvent(event)
