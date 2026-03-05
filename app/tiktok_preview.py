import os
import subprocess
import sys
import tempfile
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QHBoxLayout
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPixmap, QImage, QPainter, QFont, QColor, QPen

from app.utils import get_ffmpeg_path
from app.styles import TITLE_FONT_COLOR, TITLE_STROKE_COLOR

_SUBPROCESS_FLAGS = 0
if sys.platform == "win32":
    _SUBPROCESS_FLAGS = subprocess.CREATE_NO_WINDOW

# TikTok output dimensions
OUT_W = 1080
OUT_H = 1920
# Preview scale (display size)
PREVIEW_SCALE = 0.18


class TikTokPreviewWidget(QWidget):
    """Shows a scaled 9:16 preview of how the clip will look when exported."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._video_path = None
        self._clip = None
        self._frame_pixmap = None  # raw video frame
        self.setFixedWidth(int(OUT_W * PREVIEW_SCALE) + 20)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        header = QLabel("TikTok Preview")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet("font-weight: bold; color: #e94560; font-size: 12px; background: transparent;")
        layout.addWidget(header)

        self.preview_label = QLabel()
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setFixedSize(int(OUT_W * PREVIEW_SCALE), int(OUT_H * PREVIEW_SCALE))
        self.preview_label.setStyleSheet("background: black; border: 1px solid #0f3460; border-radius: 6px;")
        layout.addWidget(self.preview_label)

        self.refresh_btn = QPushButton("🔄 Refresh Preview")
        self.refresh_btn.clicked.connect(self.refresh)
        self.refresh_btn.setFixedHeight(28)
        layout.addWidget(self.refresh_btn)

        self.status_label = QLabel("No clip selected")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color: #666; font-size: 10px; background: transparent;")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        layout.addStretch()

    def set_video_path(self, path):
        self._video_path = path

    def set_clip(self, clip):
        self._clip = clip
        if clip:
            self.status_label.setText(f"Clip: {clip.name}")
            self.refresh()
        else:
            self.status_label.setText("No clip selected")
            self._show_blank()

    def refresh(self):
        if not self._video_path or not self._clip:
            self._show_blank()
            return
        self.status_label.setText("Generating preview...")
        # Extract a single frame from the clip's start time
        QTimer.singleShot(50, self._generate_preview)

    def _generate_preview(self):
        if not self._video_path or not self._clip:
            return

        try:
            # Extract a frame using ffmpeg
            tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            tmp.close()
            ffmpeg = get_ffmpeg_path()
            # Grab frame at 1 second into the clip (or start if clip is very short)
            seek_time = self._clip.start_time + min(1.0, self._clip.duration() / 2)
            cmd = [
                ffmpeg, "-y",
                "-ss", str(seek_time),
                "-i", self._video_path,
                "-vframes", "1",
                "-q:v", "2",
                tmp.name
            ]
            subprocess.run(
                cmd, capture_output=True, timeout=15,
                creationflags=_SUBPROCESS_FLAGS
            )

            if os.path.getsize(tmp.name) > 0:
                frame = QImage(tmp.name)
                self._compose_preview(frame)
                self.status_label.setText(f"9:16 | {self._clip.name}")
            else:
                self._show_blank()
                self.status_label.setText("Could not extract frame")

            try:
                os.remove(tmp.name)
            except Exception:
                pass

        except Exception as e:
            self.status_label.setText(f"Error: {str(e)[:50]}")
            self._show_blank()

    def _compose_preview(self, frame: QImage):
        """Compose the TikTok preview: scale video, center on black canvas, add title."""
        if frame.isNull():
            self._show_blank()
            return

        clip = self._clip
        scale = clip.scale

        # Scale the video frame
        scaled_w = int(frame.width() * scale)
        scaled_h = int(frame.height() * scale)
        scaled_frame = frame.scaled(scaled_w, scaled_h, Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)

        # Create black canvas at full output resolution then scale down for display
        canvas = QImage(OUT_W, OUT_H, QImage.Format.Format_RGB32)
        canvas.fill(QColor(0, 0, 0))

        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        # Draw scaled video centered with offset
        vid_x = (OUT_W - scaled_frame.width()) // 2 + clip.offset_x
        vid_y = (OUT_H - scaled_frame.height()) // 2 + clip.offset_y
        painter.drawImage(vid_x, vid_y, scaled_frame)

        # Draw title — ABOVE the video with a small gap
        if clip.title_text:
            font = QFont(clip.title_font, clip.title_font_size)
            font.setBold(clip.title_bold)
            font.setItalic(clip.title_italic)
            painter.setFont(font)

            title_top = max(5, vid_y - clip.title_font_size - 10)
            title_rect = canvas.rect()
            title_rect.setTop(title_top)
            title_rect.setHeight(clip.title_font_size + 20)

            # Use custom colors or defaults
            title_font_color = getattr(clip, 'title_font_color', TITLE_FONT_COLOR)
            title_stroke_color = getattr(clip, 'title_stroke_color', TITLE_STROKE_COLOR)

            # Draw stroke (outline)
            stroke_color = QColor(title_stroke_color)
            pen = QPen(stroke_color, 4)
            painter.setPen(pen)
            for dx in [-2, 0, 2]:
                for dy in [-2, 0, 2]:
                    if dx == 0 and dy == 0:
                        continue
                    shifted = title_rect.translated(dx, dy)
                    painter.drawText(shifted, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                                     clip.title_text)

            # Draw text (fill)
            painter.setPen(QColor(title_font_color))
            painter.drawText(title_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                             clip.title_text)

        # Draw subtitle preview
        if clip.subtitles:
            sub_font_name = getattr(clip, 'subtitle_font', 'Arial')
            sub_font_size = getattr(clip, 'subtitle_font_size', 32)
            sub_bold = getattr(clip, 'subtitle_bold', False)
            sub_stroke = getattr(clip, 'subtitle_stroke', 2)
            
            sub_font = QFont(sub_font_name, sub_font_size)
            sub_font.setBold(sub_bold)
            painter.setFont(sub_font)
            sample_text = clip.subtitles[0].get("text", "Subtitle preview") if clip.subtitles else ""

            sub_pos = getattr(clip, 'subtitle_position', 'bottom')
            sub_rect = canvas.rect()
            if sub_pos == 'top':
                sub_rect.setTop(80)
                sub_rect.setHeight(60)
            elif sub_pos == 'middle':
                sub_rect.setTop(OUT_H // 2 - 30)
                sub_rect.setHeight(60)
            else:
                sub_rect.setTop(OUT_H - 200)
                sub_rect.setHeight(60)

            # Use custom colors or defaults
            sub_font_color = getattr(clip, 'subtitle_font_color', '#C0C0C0')
            sub_stroke_color = getattr(clip, 'subtitle_stroke_color', '#404040')

            # Stroke (use configurable stroke width)
            stroke_color = QColor(sub_stroke_color)
            pen = QPen(stroke_color, sub_stroke)
            painter.setPen(pen)
            for dx in range(-sub_stroke, sub_stroke + 1):
                for dy in range(-sub_stroke, sub_stroke + 1):
                    if dx == 0 and dy == 0:
                        continue
                    painter.drawText(sub_rect.translated(dx, dy),
                                     Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                                     sample_text)
            painter.setPen(QColor(sub_font_color))
            painter.drawText(sub_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                             sample_text)

        painter.end()

        # Scale down for display
        display_w = int(OUT_W * PREVIEW_SCALE)
        display_h = int(OUT_H * PREVIEW_SCALE)
        display = canvas.scaled(display_w, display_h, Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation)

        self.preview_label.setPixmap(QPixmap.fromImage(display))

    def _show_blank(self):
        """Show a blank black preview."""
        display_w = int(OUT_W * PREVIEW_SCALE)
        display_h = int(OUT_H * PREVIEW_SCALE)
        blank = QImage(display_w, display_h, QImage.Format.Format_RGB32)
        blank.fill(QColor(0, 0, 0))
        self.preview_label.setPixmap(QPixmap.fromImage(blank))
