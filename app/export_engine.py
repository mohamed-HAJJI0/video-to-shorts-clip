import os
import sys
import subprocess
import tempfile
import re
import threading
import traceback
from PyQt6.QtCore import QThread, pyqtSignal

from app.utils import get_ffmpeg_path, format_time, check_nvidia_gpu, get_video_info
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

            # Probe source video dimensions for accurate positioning
            vid_info = get_video_info(self.video_path)
            src_w = vid_info.get('width', 1920)
            src_h = vid_info.get('height', 1080)

            has_music = clip.music_path and os.path.isfile(clip.music_path)

            # Build the full filter_complex graph
            # Strategy: Match the preview exactly by using overlay on a black canvas.
            # The preview (QPainter) scales the video, places it centered+offset on a
            # 1080x1920 black canvas, and naturally clips anything outside the canvas.
            # We replicate this with: black background -> scale video -> overlay -> crop.

            srt_path = None
            scale_factor = clip.scale
            W = self.OUTPUT_WIDTH   # 1080
            H = self.OUTPUT_HEIGHT  # 1920

            # Calculate overlay position (matching preview: center + offset)
            # overlay x = (W - scaled_w) / 2 + offset_x  (can be negative = video overflows left)
            # overlay y = (H - scaled_h) / 2 + offset_y  (can be negative = video overflows top)
            # In FFmpeg overlay filter, these are computed dynamically with overlay_w/overlay_h.
            ox = f"({W}-overlay_w)/2+{clip.offset_x}"
            oy = f"({H}-overlay_h)/2+{clip.offset_y}"

            # Build filter_complex parts for video
            # 1) Scale the input video by the user's factor (can exceed canvas size — that's fine)
            vid_filters = [f"scale=iw*{scale_factor}:ih*{scale_factor}"]

            # 2) Create black background canvas at output resolution
            bg_filter = f"color=black:s={W}x{H}:r=30:d={clip.end_time - clip.start_time}"

            # 3) Compose: overlay scaled video onto black canvas (overflow is naturally cropped)
            # Then crop to exact output size to guarantee dimensions
            overlay_filter = f"overlay={ox}:{oy}:shortest=1,crop={W}:{H}:0:0"

            # 4) Title overlay — drawn on the final canvas at the correct absolute position
            # Preview puts title at: x=centered, y=vid_y+5  where vid_y=(H-scaled_h)/2+offset_y
            title_filter = ""
            if clip.title_text:
                escaped_title = _escape_ffmpeg_text(clip.title_text)
                font_file = _resolve_font_file(clip.title_font)
                if font_file:
                    escaped_fontfile = _escape_ffmpeg_path(font_file)
                    font_param = f":fontfile='{escaped_fontfile}'"
                else:
                    font_param = f":font='{_escape_ffmpeg_text(clip.title_font)}'"
                # Title y position: ABOVE the video with a small gap
                # vid_y = (H - scaled_h) / 2 + offset_y  (top edge of video)
                # title_y = vid_y - font_size - 10  (above with 10px gap)
                scaled_h = int(src_h * scale_factor)
                vid_y = (H - scaled_h) // 2 + clip.offset_y
                title_y = max(0, vid_y - clip.title_font_size - 10)
                
                # Use custom colors or defaults
                title_font_color = getattr(clip, 'title_font_color', TITLE_FONT_COLOR)
                title_stroke_color = getattr(clip, 'title_stroke_color', TITLE_STROKE_COLOR)
                
                title_filter = (
                    f",drawtext=text='{escaped_title}'"
                    f"{font_param}"
                    f":fontsize={clip.title_font_size}"
                    f":fontcolor={title_font_color}"
                    f":borderw=3:bordercolor={title_stroke_color}"
                    f":x=(w-text_w)/2:y={title_y}"
                )

            # 5) Subtitle overlay — use a full ASS file so alignment is baked in
            # (SRT + force_style doesn't reliably override alignment/position)
            sub_filter = ""
            if clip.subtitles:
                sub_pos = getattr(clip, 'subtitle_position', 'bottom')
                sub_font = getattr(clip, 'subtitle_font', 'Arial')
                sub_font_size = getattr(clip, 'subtitle_font_size', 32)
                sub_bold = getattr(clip, 'subtitle_bold', False)
                sub_stroke = getattr(clip, 'subtitle_stroke', 2)
                sub_font_color = getattr(clip, 'subtitle_font_color', '#C0C0C0')
                sub_stroke_color = getattr(clip, 'subtitle_stroke_color', '#404040')
                srt_path = self._generate_ass(clip, sub_pos, sub_font, sub_font_size, sub_bold, sub_stroke, 
                                              sub_font_color, sub_stroke_color, W, H)
                if srt_path:
                    escaped_srt = _escape_ffmpeg_path(srt_path)
                    sub_filter = f",ass='{escaped_srt}'"

            # Build FFmpeg command
            safe_name = re.sub(r'[^\w\-.]', '_', clip.name)
            output_path = os.path.join(self.output_dir, f"{safe_name}.mp4")

            cmd = [
                ffmpeg, "-y",
                "-ss", str(clip.start_time),
                "-t", str(duration),
                "-i", self.video_path,
                "-f", "lavfi", "-i", bg_filter,
            ]

            if has_music:
                cmd.extend(["-i", clip.music_path])

            # Build filter_complex string combining video and audio
            fc_parts = []

            # Video pipeline: scale input -> overlay on black bg -> title -> subtitles
            vid_chain = ",".join(vid_filters)
            fc_parts.append(f"[0:v]{vid_chain}[scaled]")
            fc_parts.append(f"[1:v][scaled]{overlay_filter}{title_filter}{sub_filter}[vout]")

            # Audio pipeline (music is input [2] because [1] is the black background)
            if has_music:
                orig_vol = clip.original_audio_volume
                music_vol = clip.music_volume
                fc_parts.append(f"[0:a]volume={orig_vol}[a0]")
                fc_parts.append(f"[2:a]volume={music_vol},atrim=0:{duration},asetpts=PTS-STARTPTS[a1]")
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

    def _generate_ass(self, clip, sub_pos, font_name, font_size, bold, stroke, 
                      font_color, stroke_color, play_res_x, play_res_y):
        """Generate an ASS subtitle file with styling/alignment baked in."""
        path = os.path.join(tempfile.gettempdir(), f"clip_{clip.id}_subs.ass")

        # ASS Alignment: 2=bottom-center, 5=middle-center, 8=top-center
        if sub_pos == 'top':
            alignment = 8
            margin_v = 80
        elif sub_pos == 'middle':
            alignment = 5
            margin_v = 30
        else:
            alignment = 2
            margin_v = 200

        bold_val = -1 if bold else 0  # ASS: -1=bold, 0=normal
        
        # Convert hex colors to ASS BGR format (&HAABBGGRR)
        def hex_to_ass(hex_color):
            hex_color = hex_color.lstrip('#')
            r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
            return f"&H00{b:02X}{g:02X}{r:02X}"
        
        primary_color = hex_to_ass(font_color)
        outline_color = hex_to_ass(stroke_color)

        try:
            with open(path, "w", encoding="utf-8") as f:
                # ASS header
                f.write("[Script Info]\n")
                f.write(f"PlayResX: {play_res_x}\n")
                f.write(f"PlayResY: {play_res_y}\n")
                f.write("ScriptType: v4.00+\n")
                f.write("WrapStyle: 0\n")
                f.write("\n")

                # Styles
                f.write("[V4+ Styles]\n")
                f.write("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
                        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
                        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
                        "Alignment, MarginL, MarginR, MarginV, Encoding\n")
                f.write(
                    f"Style: Default,{font_name},{font_size},"
                    f"{primary_color},&H000000FF,{outline_color},&H00000000,"
                    f"{bold_val},0,0,0,100,100,0,0,1,{stroke},0,"
                    f"{alignment},0,0,{margin_v},1\n"
                )
                f.write("\n")

                # Events
                f.write("[Events]\n")
                f.write("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")

                for sub in clip.subtitles:
                    start = self._format_ass_time(sub["start"])
                    end = self._format_ass_time(sub["end"])
                    text = sub["text"].strip().replace("\n", "\\N")
                    f.write(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}\n")

            return path
        except Exception as e:
            print(f"ASS generation error: {e}")
            return None

    @staticmethod
    def _format_ass_time(seconds):
        """Format seconds to ASS time: H:MM:SS.cc"""
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = seconds % 60
        cs = int((s - int(s)) * 100)
        return f"{h}:{m:02d}:{int(s):02d}.{cs:02d}"
