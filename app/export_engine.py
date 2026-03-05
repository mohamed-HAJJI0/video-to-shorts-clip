import os
import sys
import subprocess
import tempfile
import re
import threading
import traceback
from PyQt6.QtCore import QThread, pyqtSignal

from app.utils import get_ffmpeg_path, format_time, check_nvidia_gpu
from app.styles import (
    TITLE_FONT_COLOR, TITLE_STROKE_COLOR,
    SUBTITLE_FONT_COLOR, SUBTITLE_STROKE_COLOR
)

_SUBPROCESS_FLAGS = 0
if sys.platform == "win32":
    _SUBPROCESS_FLAGS = subprocess.CREATE_NO_WINDOW


def _escape_ffmpeg_text(text):
    """Escape special characters for FFmpeg drawtext filter."""
    text = text.replace("\\", "\\\\")
    text = text.replace(":", "\\:")
    text = text.replace("'", "\\'")
    text = text.replace("%", "%%")
    return text


def _escape_ffmpeg_path(path):
    """Escape a Windows file path for FFmpeg filter use."""
    path = path.replace("\\", "/")
    path = path.replace(":", "\\:")
    return path


def _resolve_font_file(font_name):
    """Resolve a font name like 'Arial' to its .ttf path on Windows."""
    fonts_dir = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    # Common mapping of font names to filenames
    name_map = {
        "arial": "arial.ttf",
        "arial bold": "arialbd.ttf",
        "times new roman": "times.ttf",
        "courier new": "cour.ttf",
        "verdana": "verdana.ttf",
        "tahoma": "tahoma.ttf",
        "impact": "impact.ttf",
        "comic sans ms": "comic.ttf",
        "georgia": "georgia.ttf",
        "trebuchet ms": "trebuc.ttf",
        "calibri": "calibri.ttf",
        "segoe ui": "segoeui.ttf",
        "consolas": "consola.ttf",
    }
    key = font_name.lower().strip()
    if key in name_map:
        p = os.path.join(fonts_dir, name_map[key])
        if os.path.isfile(p):
            return p
    # Try exact filename match
    for f in os.listdir(fonts_dir):
        if f.lower().startswith(key.replace(" ", "")[:5]) and f.lower().endswith(".ttf"):
            return os.path.join(fonts_dir, f)
    # Fallback to arial
    fallback = os.path.join(fonts_dir, "arial.ttf")
    if os.path.isfile(fallback):
        return fallback
    return None


class ExportWorker(QThread):
    """Exports a single clip using FFmpeg with GPU acceleration."""
    progress = pyqtSignal(int, str, float)  # clip_id, stage, percent
    finished = pyqtSignal(int)               # clip_id
    error = pyqtSignal(int, str)             # clip_id, error message
    log_output = pyqtSignal(int, str)        # clip_id, log line

    OUTPUT_WIDTH = 1080
    OUTPUT_HEIGHT = 1920

    def __init__(self, clip, video_path, output_dir, parent=None):
        super().__init__(parent)
        self.clip = clip
        self.video_path = video_path
        self.output_dir = output_dir
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            clip = self.clip
            clip_id = clip.id
            ffmpeg = get_ffmpeg_path()
            use_nvenc = check_nvidia_gpu()

            duration = clip.end_time - clip.start_time
            if duration <= 0:
                self.error.emit(clip_id, "Clip duration is zero or negative.")
                return

            self.progress.emit(clip_id, "Preparing filters...", 0)

            has_music = clip.music_path and os.path.isfile(clip.music_path)

            # Build the full filter_complex graph
            filter_parts = []

            # Video filter chain: scale -> drawtext -> pad -> subtitles
            vf_chain = []

            # Scale video to fit in TikTok frame
            scale_factor = clip.scale
            vf_chain.append(f"scale=iw*{scale_factor}:ih*{scale_factor}")

            # Title overlay BEFORE pad — title sits 5px from top of video frame
            # and moves with the video content when offset/scale changes
            if clip.title_text:
                escaped_title = _escape_ffmpeg_text(clip.title_text)
                font_file = _resolve_font_file(clip.title_font)
                if font_file:
                    escaped_fontfile = _escape_ffmpeg_path(font_file)
                    font_param = f":fontfile='{escaped_fontfile}'"
                else:
                    font_param = f":font='{_escape_ffmpeg_text(clip.title_font)}'"
                vf_chain.append(
                    f"drawtext=text='{escaped_title}'"
                    f"{font_param}"
                    f":fontsize={clip.title_font_size}"
                    f":fontcolor={TITLE_FONT_COLOR}"
                    f":borderw=3:bordercolor={TITLE_STROKE_COLOR}"
                    f":x=(w-text_w)/2:y=5"
                )

            # Pad to 1080x1920 with black background and position offset
            ox = f"({self.OUTPUT_WIDTH}-iw)/2+{clip.offset_x}"
            oy = f"({self.OUTPUT_HEIGHT}-ih)/2+{clip.offset_y}"
            vf_chain.append(
                f"pad={self.OUTPUT_WIDTH}:{self.OUTPUT_HEIGHT}:{ox}:{oy}:color=black"
            )

            # Subtitle overlay with fade animation
            srt_path = None
            if clip.subtitles:
                srt_path = self._generate_srt(clip)
                if srt_path:
                    escaped_srt = _escape_ffmpeg_path(srt_path)
                    escaped_sub_font = _escape_ffmpeg_text(clip.title_font)
                    # ASS Alignment: 2=bottom-center, 5=middle-center, 8=top-center
                    sub_pos = getattr(clip, 'subtitle_position', 'bottom')
                    if sub_pos == 'top':
                        alignment = 8
                        margin_v = 80
                    elif sub_pos == 'middle':
                        alignment = 5
                        margin_v = 0
                    else:
                        alignment = 2
                        margin_v = 120
                    vf_chain.append(
                        f"subtitles='{escaped_srt}'"
                        f":force_style='FontName={escaped_sub_font}"
                        f",FontSize=24"
                        f",PrimaryColour=&HC0C0C0"
                        f",OutlineColour=&H404040"
                        f",BorderStyle=1"
                        f",Outline=2"
                        f",Shadow=0"
                        f",Alignment={alignment}"
                        f",MarginV={margin_v}'"
                    )

            video_filter = ",".join(vf_chain)

            # Build FFmpeg command
            safe_name = re.sub(r'[^\w\-.]', '_', clip.name)
            output_path = os.path.join(self.output_dir, f"{safe_name}.mp4")

            cmd = [
                ffmpeg, "-y",
                "-ss", str(clip.start_time),
                "-t", str(duration),
                "-i", self.video_path,
            ]

            if has_music:
                cmd.extend(["-i", clip.music_path])

            # Build filter_complex string combining video and audio
            fc_parts = []

            # Video pipeline
            fc_parts.append(f"[0:v]{video_filter}[vout]")

            # Audio pipeline
            if has_music:
                orig_vol = clip.original_audio_volume
                music_vol = clip.music_volume
                fc_parts.append(f"[0:a]volume={orig_vol}[a0]")
                fc_parts.append(f"[1:a]volume={music_vol},atrim=0:{duration},asetpts=PTS-STARTPTS[a1]")
                fc_parts.append(f"[a0][a1]amix=inputs=2:duration=first[aout]")
            else:
                orig_vol = clip.original_audio_volume
                fc_parts.append(f"[0:a]volume={orig_vol}[aout]")

            filter_complex = ";".join(fc_parts)

            cmd.extend(["-filter_complex", filter_complex])
            cmd.extend(["-map", "[vout]", "-map", "[aout]"])

            # Encoder settings
            if use_nvenc:
                cmd.extend([
                    "-c:v", "h264_nvenc",
                    "-preset", "p4",
                    "-rc", "vbr",
                    "-cq", "20",
                    "-b:v", "8M",
                    "-maxrate", "12M",
                    "-bufsize", "16M",
                ])
            else:
                cmd.extend([
                    "-c:v", "libx264",
                    "-preset", "medium",
                    "-crf", "20",
                ])

            cmd.extend([
                "-c:a", "aac", "-b:a", "192k",
                "-r", "30",
                "-progress", "pipe:1",
                output_path
            ])

            self.progress.emit(clip_id, "Encoding...", 5)

            # Log the full command for debugging
            cmd_str = " ".join(f'"{c}"' if " " in c else c for c in cmd)
            self.log_output.emit(clip_id, f"CMD: {cmd_str}")

            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
                creationflags=_SUBPROCESS_FLAGS
            )

            # Read stderr in a separate thread to prevent deadlock
            # (Windows pipe buffer is only 4KB — if it fills, FFmpeg blocks)
            stderr_lines = []

            def _drain_stderr():
                try:
                    for line in process.stderr:
                        stripped = line.strip()
                        if stripped:
                            stderr_lines.append(stripped)
                            self.log_output.emit(clip_id, f"[ffmpeg] {stripped}")
                except Exception:
                    pass

            stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
            stderr_thread.start()

            # Parse FFmpeg progress from stdout
            while True:
                if self._cancelled:
                    process.kill()
                    stderr_thread.join(timeout=2)
                    self.error.emit(clip_id, "Export cancelled.")
                    return

                line = process.stdout.readline()
                if not line and process.poll() is not None:
                    break
                if line.startswith("out_time_ms="):
                    try:
                        time_us = int(line.split("=")[1].strip())
                        time_s = time_us / 1_000_000
                        pct = min(95, (time_s / duration) * 100) if duration > 0 else 0
                        self.progress.emit(clip_id, f"Encoding... {int(pct)}%", pct)
                    except ValueError:
                        pass

            process.wait(timeout=300)
            stderr_thread.join(timeout=5)
            rc = process.returncode
            if rc != 0:
                err_text = "\n".join(stderr_lines[-20:])
                self.log_output.emit(clip_id, f"FFmpeg exited with code {rc}")
                self.error.emit(clip_id, f"FFmpeg error (code {rc}):\n{err_text}")
                return

            # Clean up temp srt
            if srt_path:
                try:
                    os.remove(srt_path)
                except Exception:
                    pass

            self.progress.emit(clip_id, "Done!", 100)
            self.finished.emit(clip_id)

        except Exception as e:
            tb = traceback.format_exc()
            self.error.emit(self.clip.id, f"{str(e)}\n{tb[-300:]}")

    def _generate_srt(self, clip):
        """Generate an SRT subtitle file for the clip."""
        path = self._get_srt_path(clip)
        try:
            with open(path, "w", encoding="utf-8") as f:
                for i, sub in enumerate(clip.subtitles, 1):
                    start = format_time(sub["start"])
                    end = format_time(sub["end"])
                    start = start.replace(".", ",")
                    end = end.replace(".", ",")
                    f.write(f"{i}\n{start} --> {end}\n{sub['text']}\n\n")
            return path
        except Exception as e:
            print(f"SRT generation error: {e}")
            return None

    def _get_srt_path(self, clip):
        return os.path.join(tempfile.gettempdir(), f"clip_{clip.id}_subs.srt")
