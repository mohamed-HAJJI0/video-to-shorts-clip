from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSlider, QGroupBox, QFormLayout,
    QLineEdit, QComboBox, QSpinBox, QCheckBox,
    QDoubleSpinBox, QTimeEdit, QScrollArea, QFrame,
    QFontComboBox
)
from PyQt6.QtCore import Qt, QTime, pyqtSignal
from PyQt6.QtGui import QFontDatabase, QFont

from app.utils import format_display_time


class TimeEditWidget(QWidget):
    """Custom time edit with minutes and seconds spinboxes."""
    time_changed = pyqtSignal(float)

    def __init__(self, label_text="", parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        if label_text:
            lbl = QLabel(label_text)
            lbl.setStyleSheet("background: transparent;")
            layout.addWidget(lbl)

        self.minutes = QSpinBox()
        self.minutes.setRange(0, 999)
        self.minutes.setSuffix(" min")
        self.minutes.valueChanged.connect(self._emit_change)
        layout.addWidget(self.minutes)

        self.seconds = QSpinBox()
        self.seconds.setRange(0, 59)
        self.seconds.setSuffix(" sec")
        self.seconds.valueChanged.connect(self._emit_change)
        layout.addWidget(self.seconds)

    def set_time(self, total_seconds):
        self.minutes.blockSignals(True)
        self.seconds.blockSignals(True)
        self.minutes.setValue(int(total_seconds // 60))
        self.seconds.setValue(int(total_seconds % 60))
        self.minutes.blockSignals(False)
        self.seconds.blockSignals(False)

    def get_time(self):
        return self.minutes.value() * 60 + self.seconds.value()

    def _emit_change(self):
        self.time_changed.emit(self.get_time())


class ClipEditorWidget(QWidget):
    clip_updated = pyqtSignal(object)
    preview_clip = pyqtSignal(object)
    preview_full = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_clip = None
        self._block_signals = False
        self._init_ui()

    def _init_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        self._layout = QVBoxLayout(container)
        self._layout.setContentsMargins(12, 12, 12, 12)
        self._layout.setSpacing(12)

        self.no_clip_label = QLabel("Select a clip to edit its settings.")
        self.no_clip_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.no_clip_label.setStyleSheet("color: #666; font-size: 14px; padding: 40px; background: transparent;")
        self._layout.addWidget(self.no_clip_label)

        self.editor_widget = QWidget()
        editor_layout = QVBoxLayout(self.editor_widget)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        editor_layout.setSpacing(12)

        # --- Time Range ---
        time_group = QGroupBox("⏱ Time Range")
        time_layout = QFormLayout(time_group)

        self.start_time = TimeEditWidget()
        self.start_time.time_changed.connect(self._on_start_changed)
        time_layout.addRow("Start:", self.start_time)

        self.end_time = TimeEditWidget()
        self.end_time.time_changed.connect(self._on_end_changed)
        time_layout.addRow("End:", self.end_time)

        self.duration_label = QLabel("Duration: 00:00")
        self.duration_label.setStyleSheet("color: #aaa; background: transparent;")
        time_layout.addRow(self.duration_label)

        preview_btns = QHBoxLayout()
        self.preview_clip_btn = QPushButton("▶ Preview Clip")
        self.preview_clip_btn.setObjectName("accent")
        self.preview_clip_btn.clicked.connect(self._on_preview_clip)
        preview_btns.addWidget(self.preview_clip_btn)

        self.preview_full_btn = QPushButton("▶ Full Movie")
        self.preview_full_btn.clicked.connect(self._on_preview_full)
        preview_btns.addWidget(self.preview_full_btn)
        time_layout.addRow(preview_btns)

        editor_layout.addWidget(time_group)

        # --- Scale & Position ---
        scale_group = QGroupBox("🎬 Scale & Position (TikTok 9:16)")
        scale_layout = QFormLayout(scale_group)

        self.scale_slider = QSlider(Qt.Orientation.Horizontal)
        self.scale_slider.setRange(10, 300)
        self.scale_slider.setValue(100)
        self.scale_slider.valueChanged.connect(self._on_scale_changed)
        self.scale_label = QLabel("100%")
        self.scale_label.setFixedWidth(50)
        self.scale_label.setStyleSheet("background: transparent;")
        scale_row = QHBoxLayout()
        scale_row.addWidget(self.scale_slider, 1)
        scale_row.addWidget(self.scale_label)
        scale_layout.addRow("Scale:", scale_row)

        self.offset_x = QSpinBox()
        self.offset_x.setRange(-2000, 2000)
        self.offset_x.setSuffix(" px")
        self.offset_x.valueChanged.connect(self._on_offset_changed)
        scale_layout.addRow("Offset X:", self.offset_x)

        self.offset_y = QSpinBox()
        self.offset_y.setRange(-2000, 2000)
        self.offset_y.setSuffix(" px")
        self.offset_y.valueChanged.connect(self._on_offset_changed)
        scale_layout.addRow("Offset Y:", self.offset_y)

        editor_layout.addWidget(scale_group)

        # --- Title ---
        title_group = QGroupBox("✏️ Title")
        title_layout = QFormLayout(title_group)

        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("Enter clip title...")
        self.title_input.textChanged.connect(self._on_title_changed)
        title_layout.addRow("Text:", self.title_input)

        self.font_combo = QComboBox()
        families = QFontDatabase.families()
        self.font_combo.addItems(families)
        idx = self.font_combo.findText("Arial")
        if idx >= 0:
            self.font_combo.setCurrentIndex(idx)
        self.font_combo.currentTextChanged.connect(self._on_font_changed)
        title_layout.addRow("Font:", self.font_combo)

        self.font_size = QSpinBox()
        self.font_size.setRange(12, 200)
        self.font_size.setValue(64)
        self.font_size.setSuffix(" px")
        self.font_size.valueChanged.connect(self._on_font_size_changed)
        title_layout.addRow("Size:", self.font_size)

        style_row = QHBoxLayout()
        self.bold_check = QCheckBox("Bold")
        self.bold_check.setChecked(True)
        self.bold_check.toggled.connect(self._on_style_changed)
        style_row.addWidget(self.bold_check)

        self.italic_check = QCheckBox("Italic")
        self.italic_check.toggled.connect(self._on_style_changed)
        style_row.addWidget(self.italic_check)
        style_row.addStretch()
        title_layout.addRow("Style:", style_row)

        editor_layout.addWidget(title_group)

        # --- Subtitle Settings ---
        sub_pos_group = QGroupBox("💬 Subtitle Settings")
        sub_pos_layout = QFormLayout(sub_pos_group)

        self.sub_pos_combo = QComboBox()
        self.sub_pos_combo.addItems(["Bottom", "Middle", "Top"])
        self.sub_pos_combo.currentTextChanged.connect(self._on_sub_pos_changed)
        sub_pos_layout.addRow("Position:", self.sub_pos_combo)

        self.sub_font_combo = QFontComboBox()
        self.sub_font_combo.setCurrentFont(QFont("Arial"))
        self.sub_font_combo.currentFontChanged.connect(self._on_sub_font_changed)
        sub_pos_layout.addRow("Font:", self.sub_font_combo)

        self.sub_font_size = QSpinBox()
        self.sub_font_size.setRange(12, 100)
        self.sub_font_size.setValue(32)
        self.sub_font_size.setSuffix(" px")
        self.sub_font_size.valueChanged.connect(self._on_sub_font_size_changed)
        sub_pos_layout.addRow("Font Size:", self.sub_font_size)

        self.sub_bold_check = QCheckBox("Bold")
        self.sub_bold_check.stateChanged.connect(self._on_sub_bold_changed)
        sub_pos_layout.addRow("Style:", self.sub_bold_check)

        self.sub_stroke_spin = QSpinBox()
        self.sub_stroke_spin.setRange(0, 10)
        self.sub_stroke_spin.setValue(2)
        self.sub_stroke_spin.setSuffix(" px")
        self.sub_stroke_spin.valueChanged.connect(self._on_sub_stroke_changed)
        sub_pos_layout.addRow("Stroke:", self.sub_stroke_spin)

        editor_layout.addWidget(sub_pos_group)

        # --- Audio Volume ---
        audio_group = QGroupBox("🔊 Audio")
        audio_layout = QFormLayout(audio_group)

        self.orig_volume = QSlider(Qt.Orientation.Horizontal)
        self.orig_volume.setRange(0, 100)
        self.orig_volume.setValue(100)
        self.orig_volume.valueChanged.connect(self._on_orig_volume_changed)
        self.orig_vol_label = QLabel("100%")
        self.orig_vol_label.setFixedWidth(40)
        self.orig_vol_label.setStyleSheet("background: transparent;")
        orig_row = QHBoxLayout()
        orig_row.addWidget(self.orig_volume, 1)
        orig_row.addWidget(self.orig_vol_label)
        audio_layout.addRow("Movie Audio:", orig_row)

        self.music_vol = QSlider(Qt.Orientation.Horizontal)
        self.music_vol.setRange(0, 100)
        self.music_vol.setValue(50)
        self.music_vol.valueChanged.connect(self._on_music_vol_changed)
        self.music_vol_label = QLabel("50%")
        self.music_vol_label.setFixedWidth(40)
        self.music_vol_label.setStyleSheet("background: transparent;")
        music_row = QHBoxLayout()
        music_row.addWidget(self.music_vol, 1)
        music_row.addWidget(self.music_vol_label)
        audio_layout.addRow("Music Volume:", music_row)

        self.music_label = QLabel("No music assigned")
        self.music_label.setStyleSheet("color: #666; background: transparent;")
        self.music_label.setWordWrap(True)
        audio_layout.addRow(self.music_label)

        editor_layout.addWidget(audio_group)

        editor_layout.addStretch()
        self.editor_widget.hide()
        self._layout.addWidget(self.editor_widget)

        scroll.setWidget(container)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    def set_clip(self, clip):
        self._block_signals = True
        self._current_clip = clip
        if clip is None:
            self.editor_widget.hide()
            self.no_clip_label.show()
            self._block_signals = False
            return

        self.no_clip_label.hide()
        self.editor_widget.show()

        self.start_time.set_time(clip.start_time)
        self.end_time.set_time(clip.end_time)
        self._update_duration_label()

        self.scale_slider.setValue(int(clip.scale * 100))
        self.offset_x.setValue(clip.offset_x)
        self.offset_y.setValue(clip.offset_y)

        self.title_input.setText(clip.title_text)
        idx = self.font_combo.findText(clip.title_font)
        if idx >= 0:
            self.font_combo.setCurrentIndex(idx)
        self.font_size.setValue(clip.title_font_size)
        self.bold_check.setChecked(clip.title_bold)
        self.italic_check.setChecked(clip.title_italic)

        self.orig_volume.setValue(int(clip.original_audio_volume * 100))
        self.music_vol.setValue(int(clip.music_volume * 100))

        pos_map = {"bottom": "Bottom", "middle": "Middle", "top": "Top"}
        idx = self.sub_pos_combo.findText(pos_map.get(clip.subtitle_position, "Bottom"))
        if idx >= 0:
            self.sub_pos_combo.setCurrentIndex(idx)

        sub_font = getattr(clip, 'subtitle_font', 'Arial')
        idx = self.sub_font_combo.findText(sub_font)
        if idx >= 0:
            self.sub_font_combo.setCurrentIndex(idx)

        self.sub_font_size.setValue(getattr(clip, 'subtitle_font_size', 32))
        self.sub_bold_check.setChecked(getattr(clip, 'subtitle_bold', False))
        self.sub_stroke_spin.setValue(getattr(clip, 'subtitle_stroke', 2))

        if clip.music_path:
            import os
            self.music_label.setText(f"♫ {os.path.basename(clip.music_path)}")
        else:
            self.music_label.setText("No music assigned")

        self._block_signals = False

    def _update_duration_label(self):
        if self._current_clip:
            d = self._current_clip.duration()
            self.duration_label.setText(f"Duration: {format_display_time(d)}")

    def _emit_update(self):
        if not self._block_signals and self._current_clip:
            self.clip_updated.emit(self._current_clip)

    def _on_start_changed(self, val):
        if self._current_clip and not self._block_signals:
            self._current_clip.start_time = val
            self._update_duration_label()
            self._emit_update()

    def _on_end_changed(self, val):
        if self._current_clip and not self._block_signals:
            self._current_clip.end_time = val
            self._update_duration_label()
            self._emit_update()

    def _on_scale_changed(self, val):
        self.scale_label.setText(f"{val}%")
        if self._current_clip and not self._block_signals:
            self._current_clip.scale = val / 100.0
            self._emit_update()

    def _on_offset_changed(self):
        if self._current_clip and not self._block_signals:
            self._current_clip.offset_x = self.offset_x.value()
            self._current_clip.offset_y = self.offset_y.value()
            self._emit_update()

    def _on_title_changed(self, text):
        if self._current_clip and not self._block_signals:
            self._current_clip.title_text = text
            self._emit_update()

    def _on_font_changed(self, font):
        if self._current_clip and not self._block_signals:
            self._current_clip.title_font = font
            self._emit_update()

    def _on_font_size_changed(self, val):
        if self._current_clip and not self._block_signals:
            self._current_clip.title_font_size = val
            self._emit_update()

    def _on_style_changed(self):
        if self._current_clip and not self._block_signals:
            self._current_clip.title_bold = self.bold_check.isChecked()
            self._current_clip.title_italic = self.italic_check.isChecked()
            self._emit_update()

    def _on_orig_volume_changed(self, val):
        self.orig_vol_label.setText(f"{val}%")
        if self._current_clip and not self._block_signals:
            self._current_clip.original_audio_volume = val / 100.0
            self._emit_update()

    def _on_music_vol_changed(self, val):
        self.music_vol_label.setText(f"{val}%")
        if self._current_clip and not self._block_signals:
            self._current_clip.music_volume = val / 100.0
            self._emit_update()

    def _on_sub_pos_changed(self, text):
        if self._current_clip and not self._block_signals:
            self._current_clip.subtitle_position = text.lower()
            self._emit_update()

    def _on_sub_font_size_changed(self, val):
        if self._current_clip and not self._block_signals:
            self._current_clip.subtitle_font_size = val
            self._emit_update()

    def _on_sub_font_changed(self, font):
        if self._current_clip and not self._block_signals:
            self._current_clip.subtitle_font = font.family()
            self._emit_update()

    def _on_sub_bold_changed(self):
        if self._current_clip and not self._block_signals:
            self._current_clip.subtitle_bold = self.sub_bold_check.isChecked()
            self._emit_update()

    def _on_sub_stroke_changed(self, val):
        if self._current_clip and not self._block_signals:
            self._current_clip.subtitle_stroke = val
            self._emit_update()

    def _on_preview_clip(self):
        if self._current_clip:
            self.preview_clip.emit(self._current_clip)

    def _on_preview_full(self):
        self.preview_full.emit()
