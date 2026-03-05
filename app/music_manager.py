import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QListWidget, QListWidgetItem, QGroupBox,
    QFileDialog
)
from PyQt6.QtCore import Qt, pyqtSignal


class MusicDropZone(QLabel):
    """A drag-and-drop zone for music files."""
    files_dropped = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setText("🎵 Drop music files here\nor click 'Add Music'")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(80)
        self.setStyleSheet("""
            QLabel {
                border: 2px dashed #0f3460;
                border-radius: 12px;
                color: #666;
                font-size: 13px;
                padding: 16px;
                background: #16213e;
            }
        """)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet("""
                QLabel {
                    border: 2px dashed #e94560;
                    border-radius: 12px;
                    color: #e94560;
                    font-size: 13px;
                    padding: 16px;
                    background: #1e2a4a;
                }
            """)

    def dragLeaveEvent(self, event):
        self.setStyleSheet("""
            QLabel {
                border: 2px dashed #0f3460;
                border-radius: 12px;
                color: #666;
                font-size: 13px;
                padding: 16px;
                background: #16213e;
            }
        """)

    def dropEvent(self, event):
        self.setStyleSheet("""
            QLabel {
                border: 2px dashed #0f3460;
                border-radius: 12px;
                color: #666;
                font-size: 13px;
                padding: 16px;
                background: #16213e;
            }
        """)
        files = []
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith((".mp3", ".wav", ".ogg", ".flac", ".aac", ".m4a", ".wma")):
                files.append(path)
        if files:
            self.files_dropped.emit(files)


class MusicManagerWidget(QWidget):
    music_assigned = pyqtSignal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.music_files = []
        self._current_clip = None
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        group = QGroupBox("🎵 Music Library")
        group_layout = QVBoxLayout(group)

        self.drop_zone = MusicDropZone()
        self.drop_zone.files_dropped.connect(self._add_music_files)
        group_layout.addWidget(self.drop_zone)

        btn_row = QHBoxLayout()
        self.add_btn = QPushButton("+ Add Music")
        self.add_btn.clicked.connect(self._browse_music)
        btn_row.addWidget(self.add_btn)

        self.remove_btn = QPushButton("Remove")
        self.remove_btn.clicked.connect(self._remove_selected)
        btn_row.addWidget(self.remove_btn)
        group_layout.addLayout(btn_row)

        self.music_list = QListWidget()
        self.music_list.setMinimumHeight(100)
        group_layout.addWidget(self.music_list, 1)

        self.assign_btn = QPushButton("🎶 Assign to Selected Clip")
        self.assign_btn.setObjectName("accent")
        self.assign_btn.clicked.connect(self._assign_to_clip)
        self.assign_btn.setEnabled(False)
        group_layout.addWidget(self.assign_btn)

        self.info_label = QLabel("No music files loaded.")
        self.info_label.setStyleSheet("color: #666; font-size: 11px; background: transparent;")
        group_layout.addWidget(self.info_label)

        layout.addWidget(group)

    def set_clip(self, clip):
        self._current_clip = clip
        self.assign_btn.setEnabled(clip is not None and self.music_list.currentRow() >= 0)

    def _browse_music(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Select Music Files", "",
            "Audio Files (*.mp3 *.wav *.ogg *.flac *.aac *.m4a *.wma)"
        )
        if files:
            self._add_music_files(files)

    def _add_music_files(self, files):
        for f in files:
            if f not in self.music_files:
                self.music_files.append(f)
                item = QListWidgetItem(f"♫ {os.path.basename(f)}")
                item.setData(Qt.ItemDataRole.UserRole, f)
                item.setToolTip(f)
                self.music_list.addItem(item)
        self._update_info()
        self.music_list.currentRowChanged.connect(self._on_selection)

    def _remove_selected(self):
        row = self.music_list.currentRow()
        if row < 0:
            return
        item = self.music_list.takeItem(row)
        path = item.data(Qt.ItemDataRole.UserRole)
        if path in self.music_files:
            self.music_files.remove(path)
        self._update_info()

    def _assign_to_clip(self):
        if not self._current_clip:
            return
        row = self.music_list.currentRow()
        if row < 0:
            return
        item = self.music_list.item(row)
        path = item.data(Qt.ItemDataRole.UserRole)
        self._current_clip.music_path = path
        self.music_assigned.emit(path, self._current_clip)

    def _on_selection(self, row):
        self.assign_btn.setEnabled(row >= 0 and self._current_clip is not None)

    def _update_info(self):
        count = len(self.music_files)
        if count == 0:
            self.info_label.setText("No music files loaded.")
        else:
            self.info_label.setText(f"{count} music track(s) in library.")
