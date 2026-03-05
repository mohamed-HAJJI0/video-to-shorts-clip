import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QProgressBar, QScrollArea, QFrame,
    QFileDialog, QMessageBox, QGroupBox, QTextEdit, QSplitter
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QTextCursor

from app.export_engine import ExportWorker
from app.utils import ensure_dir


class ClipExportCard(QFrame):
    """A card showing export progress for one clip."""
    def __init__(self, clip, parent=None):
        super().__init__(parent)
        self.clip = clip
        self.setStyleSheet("""
            QFrame {
                background: #16213e;
                border: 1px solid #0f3460;
                border-radius: 8px;
                padding: 8px;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setSpacing(4)

        top_row = QHBoxLayout()
        self.name_label = QLabel(f"🎬 {clip.name}")
        self.name_label.setStyleSheet("font-weight: bold; font-size: 13px; border: none; background: transparent;")
        top_row.addWidget(self.name_label)

        self.status_label = QLabel("⏳ Waiting...")
        self.status_label.setStyleSheet("color: #aaa; font-size: 12px; border: none; background: transparent;")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        top_row.addWidget(self.status_label)
        layout.addLayout(top_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet("border: none;")
        layout.addWidget(self.progress_bar)

        self.stage_label = QLabel("")
        self.stage_label.setStyleSheet("color: #666; font-size: 11px; border: none; background: transparent;")
        layout.addWidget(self.stage_label)

    def update_progress(self, stage, percent):
        self.progress_bar.setValue(int(percent))
        self.stage_label.setText(stage)
        if percent >= 100:
            self.status_label.setText("✅ Done!")
            self.status_label.setStyleSheet("color: #4ecca3; font-size: 12px; border: none; background: transparent;")
            self.setStyleSheet("""
                QFrame {
                    background: #16213e;
                    border: 1px solid #4ecca3;
                    border-radius: 8px;
                    padding: 8px;
                }
            """)
        else:
            self.status_label.setText(f"⚙️ {int(percent)}%")
            self.status_label.setStyleSheet("color: #e94560; font-size: 12px; border: none; background: transparent;")

    def set_error(self, msg):
        self.status_label.setText("❌ Error")
        self.status_label.setStyleSheet("color: #ff4444; font-size: 12px; border: none; background: transparent;")
        self.stage_label.setText(msg[:100])
        self.setStyleSheet("""
            QFrame {
                background: #2a1a1a;
                border: 1px solid #ff4444;
                border-radius: 8px;
                padding: 8px;
            }
        """)


class ExportDashboardWidget(QWidget):
    export_started = pyqtSignal()
    export_finished = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._workers = []
        self._cards = {}
        self._video_path = None
        self._clips = []
        self._output_dir = ""
        self._completed = 0
        self._total = 0
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        header = QLabel("📤 Export Dashboard")
        header.setStyleSheet("font-size: 18px; font-weight: bold; color: #e94560; background: transparent;")
        layout.addWidget(header)

        controls = QHBoxLayout()
        self.dir_btn = QPushButton("📁 Choose Output Folder")
        self.dir_btn.clicked.connect(self._choose_dir)
        controls.addWidget(self.dir_btn)

        self.dir_label = QLabel("No folder selected")
        self.dir_label.setStyleSheet("color: #aaa; background: transparent;")
        self.dir_label.setWordWrap(True)
        controls.addWidget(self.dir_label, 1)
        layout.addLayout(controls)

        self.export_btn = QPushButton("🚀 Export All Clips")
        self.export_btn.setObjectName("accent")
        self.export_btn.setMinimumHeight(44)
        self.export_btn.setStyleSheet("""
            QPushButton {
                background-color: #e94560;
                border: none;
                color: white;
                font-size: 15px;
                font-weight: bold;
                border-radius: 8px;
            }
            QPushButton:hover { background-color: #ff6b6b; }
            QPushButton:disabled { background-color: #444; color: #888; }
        """)
        self.export_btn.clicked.connect(self._start_export)
        layout.addWidget(self.export_btn)

        self.cancel_btn = QPushButton("⏹ Cancel Export")
        self.cancel_btn.clicked.connect(self._cancel_export)
        self.cancel_btn.hide()
        layout.addWidget(self.cancel_btn)

        self.overall_bar = QProgressBar()
        self.overall_bar.setRange(0, 100)
        self.overall_bar.setValue(0)
        self.overall_bar.setMinimumHeight(24)
        self.overall_bar.hide()
        layout.addWidget(self.overall_bar)

        self.overall_label = QLabel("")
        self.overall_label.setStyleSheet("color: #aaa; font-size: 12px; background: transparent;")
        self.overall_label.hide()
        layout.addWidget(self.overall_label)

        # Splitter: clip cards on top, log on bottom
        splitter = QSplitter(Qt.Orientation.Vertical)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(8)
        self.cards_layout.addStretch()

        scroll.setWidget(self.cards_container)
        splitter.addWidget(scroll)

        # Log panel
        log_widget = QWidget()
        log_layout = QVBoxLayout(log_widget)
        log_layout.setContentsMargins(0, 4, 0, 0)
        log_layout.setSpacing(4)

        log_header = QLabel("📋 Export Log")
        log_header.setStyleSheet("font-weight: bold; color: #aaa; font-size: 12px; background: transparent;")
        log_layout.addWidget(log_header)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet(
            "background: #0a0a1a; color: #4ecca3; font-family: Consolas, monospace; "
            "font-size: 11px; border: 1px solid #0f3460; border-radius: 4px;"
        )
        self.log_text.setMaximumHeight(150)
        log_layout.addWidget(self.log_text)

        splitter.addWidget(log_widget)
        splitter.setSizes([300, 150])

        layout.addWidget(splitter, 1)

    def set_data(self, video_path, clips):
        self._video_path = video_path
        self._clips = clips

    def _choose_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Choose Output Folder")
        if d:
            self._output_dir = d
            self.dir_label.setText(d)

    def _start_export(self):
        if not self._video_path:
            QMessageBox.warning(self, "Error", "No video loaded.")
            return
        if not self._clips:
            QMessageBox.warning(self, "Error", "No clips to export.")
            return
        if not self._output_dir:
            self._choose_dir()
            if not self._output_dir:
                return

        ensure_dir(self._output_dir)

        # Clear previous cards
        for card in self._cards.values():
            card.setParent(None)
            card.deleteLater()
        self._cards.clear()
        self._workers.clear()

        # Remove stretch
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)

        # Create cards for each clip
        self._completed = 0
        self._total = len(self._clips)
        for clip in self._clips:
            card = ClipExportCard(clip)
            self._cards[clip.id] = card
            self.cards_layout.addWidget(card)

        self.cards_layout.addStretch()

        self.overall_bar.show()
        self.overall_bar.setValue(0)
        self.overall_label.show()
        self.overall_label.setText(f"Exporting 0/{self._total} clips...")
        self.export_btn.setEnabled(False)
        self.cancel_btn.show()

        self.log_text.clear()
        self.log_text.append("[Export started]")
        self.export_started.emit()

        # Start workers sequentially (one at a time to max out GPU)
        self._pending_clips = list(self._clips)
        self._start_next_worker()

    def _start_next_worker(self):
        if not self._pending_clips:
            return
        clip = self._pending_clips.pop(0)
        worker = ExportWorker(clip, self._video_path, self._output_dir)
        worker.progress.connect(self._on_progress)
        worker.finished.connect(self._on_clip_finished)
        worker.error.connect(self._on_clip_error)
        worker.log_output.connect(self._on_log)
        self._workers.append(worker)

        if clip.id in self._cards:
            self._cards[clip.id].update_progress("Starting...", 1)

        worker.start()

    def _on_log(self, clip_id, line):
        # Find clip name
        name = f"Clip {clip_id}"
        for c in self._clips:
            if c.id == clip_id:
                name = c.name
                break
        self.log_text.append(f"[{name}] {line}")
        self.log_text.moveCursor(QTextCursor.MoveOperation.End)

    def _on_progress(self, clip_id, stage, percent):
        if clip_id in self._cards:
            self._cards[clip_id].update_progress(stage, percent)

    def _on_clip_finished(self, clip_id):
        self._completed += 1
        pct = int((self._completed / self._total) * 100)
        self.overall_bar.setValue(pct)
        self.overall_label.setText(f"Exported {self._completed}/{self._total} clips.")

        if self._completed >= self._total:
            self._on_all_done()
        else:
            self._start_next_worker()

    def _on_clip_error(self, clip_id, msg):
        self.log_text.append(f"[ERROR] Clip {clip_id}: {msg}")
        self.log_text.moveCursor(QTextCursor.MoveOperation.End)
        if clip_id in self._cards:
            self._cards[clip_id].set_error(msg)
        self._completed += 1
        pct = int((self._completed / self._total) * 100)
        self.overall_bar.setValue(pct)
        self.overall_label.setText(f"Exported {self._completed}/{self._total} clips (with errors).")

        if self._completed >= self._total:
            self._on_all_done()
        else:
            self._start_next_worker()

    def _on_all_done(self):
        self.log_text.append("[Export complete]")
        self.log_text.moveCursor(QTextCursor.MoveOperation.End)
        self.export_btn.setEnabled(True)
        self.cancel_btn.hide()
        self.overall_label.setText(f"✅ All {self._total} clips processed!")
        self.export_finished.emit()
        QMessageBox.information(
            self, "Export Complete",
            f"All {self._total} clips have been exported to:\n{self._output_dir}"
        )

    def _cancel_export(self):
        for w in self._workers:
            w.cancel()
        self._pending_clips.clear()
        self.export_btn.setEnabled(True)
        self.cancel_btn.hide()
        self.overall_label.setText("Export cancelled.")
