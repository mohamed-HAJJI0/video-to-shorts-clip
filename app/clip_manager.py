from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QListWidget, QListWidgetItem, QLabel, QMenu
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QAction

from app.utils import format_display_time


class ClipData:
    """Data model for a single clip."""
    _counter = 0

    def __init__(self):
        ClipData._counter += 1
        self.id = ClipData._counter
        self.name = f"Clip {self.id}"
        self.start_time = 0.0
        self.end_time = 10.0
        self.scale = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self.title_text = ""
        self.title_font = "Arial"
        self.title_font_size = 64
        self.title_bold = True
        self.title_italic = False
        self.title_font_color = "#C0C0C0"
        self.title_stroke_color = "#404040"
        self.subtitles = []
        self.subtitle_position = "bottom"  # top, middle, bottom
        self.subtitle_font = "Arial"
        self.subtitle_font_size = 32
        self.subtitle_bold = False
        self.subtitle_stroke = 2
        self.subtitle_font_color = "#C0C0C0"
        self.subtitle_stroke_color = "#404040"
        self.music_path = None
        self.music_volume = 0.5
        self.original_audio_volume = 1.0

    def duration(self):
        return max(0, self.end_time - self.start_time)

    def __str__(self):
        return f"{self.name} ({format_display_time(self.start_time)} - {format_display_time(self.end_time)})"


class ClipManagerWidget(QWidget):
    clip_selected = pyqtSignal(object)
    clip_added = pyqtSignal(object)
    clip_removed = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.clips = []
        self._current_clip = None
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        header = QLabel("📋 Clips")
        header.setStyleSheet("font-size: 16px; font-weight: bold; color: #e94560; background: transparent;")
        layout.addWidget(header)

        self.clip_list = QListWidget()
        self.clip_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.clip_list.customContextMenuRequested.connect(self._show_context_menu)
        self.clip_list.currentRowChanged.connect(self._on_selection_changed)
        layout.addWidget(self.clip_list, 1)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(6)

        self.add_btn = QPushButton("+ Add Clip")
        self.add_btn.setObjectName("accent")
        self.add_btn.clicked.connect(lambda: self.add_clip())
        btn_layout.addWidget(self.add_btn)

        self.remove_btn = QPushButton("Remove")
        self.remove_btn.clicked.connect(self.remove_selected_clip)
        self.remove_btn.setEnabled(False)
        btn_layout.addWidget(self.remove_btn)

        layout.addLayout(btn_layout)

        self.info_label = QLabel("No clips yet. Import a movie and add clips.")
        self.info_label.setStyleSheet("color: #666; font-size: 11px; background: transparent;")
        self.info_label.setWordWrap(True)
        layout.addWidget(self.info_label)

    def add_clip(self, start_time=0, end_time=10):
        clip = ClipData()
        clip.start_time = float(start_time) if start_time is not False else 0.0
        clip.end_time = float(end_time) if end_time is not False else 10.0
        self.clips.append(clip)

        item = QListWidgetItem(str(clip))
        item.setData(Qt.ItemDataRole.UserRole, clip.id)
        self.clip_list.addItem(item)
        self.clip_list.setCurrentItem(item)

        self._update_info()
        self.clip_added.emit(clip)
        return clip

    def remove_selected_clip(self):
        row = self.clip_list.currentRow()
        if row < 0:
            return
        item = self.clip_list.takeItem(row)
        clip_id = item.data(Qt.ItemDataRole.UserRole)
        clip = self._find_clip(clip_id)
        if clip:
            self.clips.remove(clip)
            self.clip_removed.emit(clip)
        self._update_info()

    def get_current_clip(self):
        return self._current_clip

    def update_clip_display(self, clip):
        for i in range(self.clip_list.count()):
            item = self.clip_list.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == clip.id:
                item.setText(str(clip))
                break

    def _on_selection_changed(self, row):
        if row < 0:
            self._current_clip = None
            self.remove_btn.setEnabled(False)
            return
        item = self.clip_list.item(row)
        clip_id = item.data(Qt.ItemDataRole.UserRole)
        self._current_clip = self._find_clip(clip_id)
        self.remove_btn.setEnabled(True)
        if self._current_clip:
            self.clip_selected.emit(self._current_clip)

    def _find_clip(self, clip_id):
        for clip in self.clips:
            if clip.id == clip_id:
                return clip
        return None

    def _show_context_menu(self, pos):
        item = self.clip_list.itemAt(pos)
        if not item:
            return
        menu = QMenu(self)
        rename_action = QAction("Rename", self)
        duplicate_action = QAction("Duplicate", self)
        delete_action = QAction("Delete", self)

        clip_id = item.data(Qt.ItemDataRole.UserRole)
        clip = self._find_clip(clip_id)

        rename_action.triggered.connect(lambda: self._rename_clip(clip, item))
        duplicate_action.triggered.connect(lambda: self._duplicate_clip(clip))
        delete_action.triggered.connect(self.remove_selected_clip)

        menu.addAction(rename_action)
        menu.addAction(duplicate_action)
        menu.addSeparator()
        menu.addAction(delete_action)
        menu.exec(self.clip_list.mapToGlobal(pos))

    def _rename_clip(self, clip, item):
        from PyQt6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Rename Clip", "New name:", text=clip.name)
        if ok and name.strip():
            clip.name = name.strip()
            item.setText(str(clip))

    def _duplicate_clip(self, clip):
        new_clip = ClipData()
        new_clip.start_time = clip.start_time
        new_clip.end_time = clip.end_time
        new_clip.scale = clip.scale
        new_clip.offset_x = clip.offset_x
        new_clip.offset_y = clip.offset_y
        new_clip.title_text = clip.title_text
        new_clip.title_font = clip.title_font
        new_clip.title_font_size = clip.title_font_size
        new_clip.title_bold = clip.title_bold
        new_clip.title_italic = clip.title_italic
        new_clip.title_font_color = clip.title_font_color
        new_clip.title_stroke_color = clip.title_stroke_color
        new_clip.subtitles = [s.copy() for s in clip.subtitles]
        new_clip.subtitle_position = clip.subtitle_position
        new_clip.subtitle_font = clip.subtitle_font
        new_clip.subtitle_font_size = clip.subtitle_font_size
        new_clip.subtitle_bold = clip.subtitle_bold
        new_clip.subtitle_stroke = clip.subtitle_stroke
        new_clip.subtitle_font_color = clip.subtitle_font_color
        new_clip.subtitle_stroke_color = clip.subtitle_stroke_color
        new_clip.music_path = clip.music_path
        new_clip.music_volume = clip.music_volume
        new_clip.original_audio_volume = clip.original_audio_volume
        new_clip.name = f"{clip.name} (copy)"

        self.clips.append(new_clip)
        item = QListWidgetItem(str(new_clip))
        item.setData(Qt.ItemDataRole.UserRole, new_clip.id)
        self.clip_list.addItem(item)
        self._update_info()
        self.clip_added.emit(new_clip)

    def _update_info(self):
        count = len(self.clips)
        if count == 0:
            self.info_label.setText("No clips yet. Import a movie and add clips.")
        else:
            self.info_label.setText(f"{count} clip(s) ready.")
