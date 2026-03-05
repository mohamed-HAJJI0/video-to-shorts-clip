import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QSlider, QLabel, QStackedLayout
)
from PyQt6.QtCore import Qt, QUrl, pyqtSignal
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget

from app.utils import format_display_time


class VideoPlayerWidget(QWidget):
    position_changed = pyqtSignal(float)
    duration_loaded = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._duration = 0
        self._position = 0
        self._is_seeking = False
        self._clip_start = None
        self._clip_end = None
        self._video_loaded = False
        self._init_ui()
        self._init_player()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # Stacked layout to overlay label on top of video widget
        self.video_container = QWidget()
        self.video_container.setMinimumSize(480, 270)
        self.video_container.setStyleSheet("background-color: black; border-radius: 8px;")
        stack_layout = QStackedLayout(self.video_container)
        stack_layout.setStackingMode(QStackedLayout.StackingMode.StackAll)

        self.video_widget = QVideoWidget()
        self.video_widget.setStyleSheet("background-color: black;")
        stack_layout.addWidget(self.video_widget)

        self.no_video_label = QLabel("Drop a video file here or click 'Import Movie'")
        self.no_video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.no_video_label.setStyleSheet(
            "color: #666; font-size: 16px; background: transparent;"
        )
        stack_layout.addWidget(self.no_video_label)

        layout.addWidget(self.video_container, 1)

        # Controls
        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(8)

        self.play_btn = QPushButton("▶")
        self.play_btn.setFixedSize(40, 36)
        self.play_btn.clicked.connect(self.toggle_play)
        controls_layout.addWidget(self.play_btn)

        self.time_label = QLabel("00:00")
        self.time_label.setFixedWidth(50)
        self.time_label.setStyleSheet("color: #aaa; font-size: 12px; background: transparent;")
        controls_layout.addWidget(self.time_label)

        self.seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setRange(0, 1000)
        self.seek_slider.sliderPressed.connect(self._on_slider_pressed)
        self.seek_slider.sliderReleased.connect(self._on_slider_released)
        self.seek_slider.sliderMoved.connect(self._on_slider_moved)
        controls_layout.addWidget(self.seek_slider, 1)

        self.duration_label = QLabel("00:00")
        self.duration_label.setFixedWidth(50)
        self.duration_label.setStyleSheet("color: #aaa; font-size: 12px; background: transparent;")
        controls_layout.addWidget(self.duration_label)

        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(100)
        self.volume_slider.setFixedWidth(80)
        self.volume_slider.valueChanged.connect(self._on_volume_changed)
        vol_label = QLabel("🔊")
        vol_label.setStyleSheet("background: transparent;")
        controls_layout.addWidget(vol_label)
        controls_layout.addWidget(self.volume_slider)

        layout.addLayout(controls_layout)

    def _init_player(self):
        self._audio_output = QAudioOutput()
        self._audio_output.setVolume(1.0)

        self._player = QMediaPlayer()
        self._player.setAudioOutput(self._audio_output)
        self._player.setVideoOutput(self.video_widget)

        self._player.durationChanged.connect(self._on_duration_changed)
        self._player.positionChanged.connect(self._on_position_changed)
        self._player.playbackStateChanged.connect(self._on_state_changed)
        self._player.errorOccurred.connect(self._on_error)

    def load_video(self, filepath):
        self.no_video_label.hide()
        self._audio_output.setVolume(self.volume_slider.value() / 100.0)
        url = QUrl.fromLocalFile(os.path.abspath(filepath))
        self._player.setSource(url)
        self._video_loaded = True
        # Play briefly then pause so the media pipeline fully initializes audio
        self._player.play()
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(100, self._player.pause)

    def toggle_play(self):
        if not self._video_loaded:
            return
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()
        else:
            self._player.play()

    def play(self):
        if self._video_loaded:
            self._player.play()

    def pause(self):
        if self._video_loaded:
            self._player.pause()

    def seek_to(self, seconds):
        if self._video_loaded:
            self._player.setPosition(int(seconds * 1000))

    def set_clip_range(self, start, end):
        self._clip_start = start
        self._clip_end = end
        if self._video_loaded:
            self.seek_to(start)

    def clear_clip_range(self):
        self._clip_start = None
        self._clip_end = None

    def get_position(self):
        return self._player.position() / 1000.0

    def get_duration(self):
        return self._duration

    def _on_duration_changed(self, duration_ms):
        self._duration = duration_ms / 1000.0
        self.duration_label.setText(format_display_time(self._duration))
        self.duration_loaded.emit(self._duration)

    def _on_position_changed(self, position_ms):
        if self._is_seeking:
            return
        pos = position_ms / 1000.0
        self._position = pos
        self.position_changed.emit(pos)

        if self._duration > 0:
            slider_val = int((pos / self._duration) * 1000)
            self.seek_slider.blockSignals(True)
            self.seek_slider.setValue(slider_val)
            self.seek_slider.blockSignals(False)

        self.time_label.setText(format_display_time(pos))

        # Stop at clip end if a clip range is set
        if self._clip_end is not None and pos >= self._clip_end:
            self.pause()
            self.seek_to(self._clip_start if self._clip_start else 0)

    def _on_state_changed(self, state):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.play_btn.setText("⏸")
        else:
            self.play_btn.setText("▶")

    def _on_error(self, error, msg=""):
        print(f"Player error: {error} - {msg}")

    def _on_slider_pressed(self):
        self._is_seeking = True

    def _on_slider_released(self):
        self._is_seeking = False
        if self._duration > 0:
            pos = (self.seek_slider.value() / 1000.0) * self._duration
            self.seek_to(pos)

    def _on_slider_moved(self, value):
        if self._duration > 0:
            pos = (value / 1000.0) * self._duration
            self.time_label.setText(format_display_time(pos))

    def _on_volume_changed(self, value):
        self._audio_output.setVolume(value / 100.0)

    def cleanup(self):
        self._player.stop()

    def closeEvent(self, event):
        self.cleanup()
        super().closeEvent(event)
