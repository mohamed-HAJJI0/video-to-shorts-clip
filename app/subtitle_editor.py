from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QTableWidget, QTableWidgetItem, QHeaderView,
    QGroupBox, QProgressBar, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal

from app.whisper_worker import WhisperWorker
from app.utils import format_display_time


class SubtitleEditorWidget(QWidget):
    subtitles_updated = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_clip = None
        self._video_path = None
        self._worker = None
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        group = QGroupBox("💬 Subtitles")
        group_layout = QVBoxLayout(group)

        btn_row = QHBoxLayout()

        self.generate_btn = QPushButton("🎤 Generate Subtitles (AI)")
        self.generate_btn.setObjectName("accent")
        self.generate_btn.clicked.connect(self._start_generation)
        btn_row.addWidget(self.generate_btn)

        self.add_btn = QPushButton("+ Add Line")
        self.add_btn.clicked.connect(self._add_empty_subtitle)
        btn_row.addWidget(self.add_btn)

        self.remove_btn = QPushButton("- Remove")
        self.remove_btn.clicked.connect(self._remove_selected)
        btn_row.addWidget(self.remove_btn)

        group_layout.addLayout(btn_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.hide()
        group_layout.addWidget(self.progress_bar)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #aaa; font-size: 11px; background: transparent;")
        self.status_label.hide()
        group_layout.addWidget(self.status_label)

        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["Start", "End", "Text"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.cellChanged.connect(self._on_cell_changed)
        group_layout.addWidget(self.table, 1)

        hint = QLabel("Edit any cell to fix subtitles. Times are relative to clip start.")
        hint.setStyleSheet("color: #555; font-size: 11px; background: transparent;")
        hint.setWordWrap(True)
        group_layout.addWidget(hint)

        layout.addWidget(group)

    def set_video_path(self, path):
        self._video_path = path

    def set_clip(self, clip):
        self._current_clip = clip
        self._refresh_table()
        self.generate_btn.setEnabled(clip is not None)
        self.add_btn.setEnabled(clip is not None)

    def _refresh_table(self):
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        if self._current_clip and self._current_clip.subtitles:
            for sub in self._current_clip.subtitles:
                row = self.table.rowCount()
                self.table.insertRow(row)
                self.table.setItem(row, 0, QTableWidgetItem(
                    format_display_time(sub["start"])
                ))
                self.table.setItem(row, 1, QTableWidgetItem(
                    format_display_time(sub["end"])
                ))
                self.table.setItem(row, 2, QTableWidgetItem(sub["text"]))
        self.table.blockSignals(False)

    def _start_generation(self):
        if not self._current_clip or not self._video_path:
            QMessageBox.warning(self, "Error", "No clip or video loaded.")
            return

        self.generate_btn.setEnabled(False)
        self.progress_bar.show()
        self.status_label.show()
        self.status_label.setText("Starting transcription...")

        self._worker = WhisperWorker(
            self._video_path,
            self._current_clip.start_time,
            self._current_clip.end_time
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_generation_done)
        self._worker.error.connect(self._on_generation_error)
        self._worker.start()

    def _on_progress(self, msg):
        self.status_label.setText(msg)

    def _on_generation_done(self, subtitles):
        self.progress_bar.hide()
        self.status_label.setText(f"Generated {len(subtitles)} subtitle lines.")
        self.generate_btn.setEnabled(True)

        if self._current_clip:
            self._current_clip.subtitles = subtitles
            self._refresh_table()
            self.subtitles_updated.emit(self._current_clip)

    def _on_generation_error(self, msg):
        self.progress_bar.hide()
        self.status_label.setText(f"Error: {msg}")
        self.generate_btn.setEnabled(True)
        QMessageBox.critical(self, "Subtitle Generation Error", msg)

    def _add_empty_subtitle(self):
        if not self._current_clip:
            return
        new_sub = {"start": 0.0, "end": 2.0, "text": "New subtitle"}
        self._current_clip.subtitles.append(new_sub)
        self._refresh_table()
        self.subtitles_updated.emit(self._current_clip)

    def _remove_selected(self):
        if not self._current_clip:
            return
        rows = set()
        for item in self.table.selectedItems():
            rows.add(item.row())
        for row in sorted(rows, reverse=True):
            if 0 <= row < len(self._current_clip.subtitles):
                self._current_clip.subtitles.pop(row)
        self._refresh_table()
        self.subtitles_updated.emit(self._current_clip)

    def _on_cell_changed(self, row, col):
        if not self._current_clip:
            return
        if row >= len(self._current_clip.subtitles):
            return
        item = self.table.item(row, col)
        if not item:
            return
        text = item.text()
        sub = self._current_clip.subtitles[row]
        if col == 0:
            try:
                parts = text.split(":")
                if len(parts) == 2:
                    sub["start"] = int(parts[0]) * 60 + float(parts[1])
            except ValueError:
                pass
        elif col == 1:
            try:
                parts = text.split(":")
                if len(parts) == 2:
                    sub["end"] = int(parts[0]) * 60 + float(parts[1])
            except ValueError:
                pass
        elif col == 2:
            sub["text"] = text
        self.subtitles_updated.emit(self._current_clip)
