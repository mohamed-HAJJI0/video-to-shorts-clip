import os
import subprocess
import tempfile
import re
from PyQt6.QtCore import QThread, pyqtSignal

from app.utils import get_ffmpeg_path, format_time, check_nvidia_gpu
from app.styles import (
    TITLE_FONT_COLOR, TITLE_STROKE_COLOR,
    SUBTITLE_FONT_COLOR, SUBTITLE_STROKE_COLOR
)


class ExportWorker(QThread):
    """Exports a single clip using FFmpeg with GPU acceleration."""
    progress = pyqtSignal(int, str, float)  # clip_id, stage, percent
    finished = pyqtSignal(int)               # clip_id
    error = pyqtSignal(int, str)             # clip_id, error message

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

            # Build video filter chain
            vf_parts = []

            # Scale video to fit in TikTok frame
            scale_factor = clip.scale
            scaled_w = f"iw*{scale_factor}"
            scaled_h = f"ih*{scale_factor}"
            vf_parts.append(f"scale={scaled_w}:{scaled_h}")

            # Pad to 1080x1920 with black background and position offset
            ox = f"({self.OUTPUT_WIDTH}-iw)/2+{clip.offset_x}"
            oy = f"({self.OUTPUT_HEIGHT}-ih)/2+{clip.offset_y}"
            vf_parts.append(
                f"pad={self.OUTPUT_WIDTH}:{self.OUTPUT_HEIGHT}:{ox}:{oy}:color=black"
            )

            # Title overlay using drawtext
            if clip.title_text:
                font_style = ""
                if clip.title_bold:
                    font_style += ":bold=1"
                if clip.title_italic:
                    font_style += ":italic=1"
                escaped_title = clip.title_text.replace("'", "'\\''").replace(":", "\\:")
                escaped_font = clip.title_font.replace(":", "\\:").replace("'", "'\\''")
                vf_parts.append(
                    f"drawtext=text='{escaped_title}'"
                    f":fontfile=''"
                    f":font='{escaped_font}'"
                    f":fontsize={clip.title_font_size}"
                    f":fontcolor={TITLE_FONT_COLOR}"
                    f":borderw=3:bordercolor={TITLE_STROKE_COLOR}"
                    f":x=(w-text_w)/2:y=60"
                    f"{font_style}"
                )

            # Subtitle overlay with fade animation
            if clip.subtitles:
                srt_path = self._generate_srt(clip)
                if srt_path:
                    escaped_srt = srt_path.replace("\\", "/").replace(":", "\\:")
                    escaped_sub_font = clip.title_font.replace(":", "\\:").replace("'", "'\\''")
                    vf_parts.append(
                        f"subtitles='{escaped_srt}'"
                        f":force_style='FontName={escaped_sub_font}"
                        f",FontSize=24"
                        f",PrimaryColour=&HC0C0C0"
                        f",OutlineColour=&H404040"
                        f",BorderStyle=1"
                        f",Outline=2"
                        f",Shadow=0"
                        f",Alignment=2"
                        f",MarginV=120"
                        f",Fade=200\\,300'"
                    )

            vf = ",".join(vf_parts)

            # Build FFmpeg command
            safe_name = re.sub(r'[^\w\-.]', '_', clip.name)
            output_path = os.path.join(self.output_dir, f"{safe_name}.mp4")

            cmd = [
                ffmpeg, "-y",
                "-ss", str(clip.start_time),
                "-t", str(duration),
                "-i", self.video_path,
            ]

            # Add music input if assigned
            audio_filter_parts = []
            if clip.music_path and os.path.isfile(clip.music_path):
                cmd.extend(["-i", clip.music_path])
                orig_vol = clip.original_audio_volume
                music_vol = clip.music_volume
                audio_filter_parts.append(
                    f"[0:a]volume={orig_vol}[a0];"
                    f"[1:a]volume={music_vol},atrim=0:{duration}[a1];"
                    f"[a0][a1]amix=inputs=2:duration=first[aout]"
                )
            else:
                orig_vol = clip.original_audio_volume
                if orig_vol != 1.0:
                    audio_filter_parts.append(f"[0:a]volume={orig_vol}[aout]")

            cmd.extend(["-vf", vf])

            if audio_filter_parts:
                af = ";".join(audio_filter_parts)
                cmd.extend(["-filter_complex", af, "-map", "0:v", "-map", "[aout]"])
            else:
                cmd.extend(["-map", "0:v", "-map", "0:a?"])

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
                    "-gpu", "0",
                ])
            else:
                cmd.extend([
                    "-c:v", "libx264",
                    "-preset", "medium",
                    "-crf", "20",
                ])

            cmd.extend([
                "-c:a", "aac", "-b:a", "192k",
                "-s", f"{self.OUTPUT_WIDTH}x{self.OUTPUT_HEIGHT}",
                "-r", "30",
                "-progress", "pipe:1",
                output_path
            ])

            self.progress.emit(clip_id, "Encoding...", 5)

            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )

            # Parse FFmpeg progress
            while True:
                if self._cancelled:
                    process.kill()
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
                        self.progress.emit(clip_id, "Encoding...", pct)
                    except ValueError:
                        pass

            rc = process.returncode
            if rc != 0:
                stderr = process.stderr.read()
                self.error.emit(clip_id, f"FFmpeg error (code {rc}):\n{stderr[-500:]}")
                return

            # Clean up temp srt
            if clip.subtitles:
                srt_path = self._get_srt_path(clip)
                try:
                    os.remove(srt_path)
                except Exception:
                    pass

            self.progress.emit(clip_id, "Done!", 100)
            self.finished.emit(clip_id)

        except Exception as e:
            self.error.emit(self.clip.id, str(e))

    def _generate_srt(self, clip):
        """Generate an SRT subtitle file for the clip."""
        path = self._get_srt_path(clip)
        try:
            with open(path, "w", encoding="utf-8") as f:
                for i, sub in enumerate(clip.subtitles, 1):
                    start = format_time(sub["start"])
                    end = format_time(sub["end"])
                    # SRT uses comma for milliseconds
                    start = start.replace(".", ",")
                    end = end.replace(".", ",")
                    f.write(f"{i}\n{start} --> {end}\n{sub['text']}\n\n")
            return path
        except Exception as e:
            print(f"SRT generation error: {e}")
            return None

    def _get_srt_path(self, clip):
        return os.path.join(tempfile.gettempdir(), f"clip_{clip.id}_subs.srt")
