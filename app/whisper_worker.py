import os
import sys
import subprocess
import tempfile
import traceback
from PyQt6.QtCore import QThread, pyqtSignal

from app.utils import get_ffmpeg_path

# Windows-specific: hide console window for subprocesses
_SUBPROCESS_FLAGS = 0
if sys.platform == "win32":
    _SUBPROCESS_FLAGS = subprocess.CREATE_NO_WINDOW


class WhisperWorker(QThread):
    """Background thread for Whisper subtitle generation."""
    progress = pyqtSignal(str)
    finished = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, video_path, start_time, end_time, parent=None):
        super().__init__(parent)
        self.video_path = video_path
        self.start_time = start_time
        self.end_time = end_time
        self._model = None

    def run(self):
        try:
            self.progress.emit("Extracting audio from clip...")
            audio_path, err_msg = self._extract_audio()
            if not audio_path:
                self.error.emit(f"Failed to extract audio from clip.\n{err_msg}")
                return

            self.progress.emit("Loading Whisper model (this may take a moment)...")
            try:
                import whisper
                import torch
                device = "cuda" if torch.cuda.is_available() else "cpu"
            except Exception as e:
                self.error.emit(
                    f"Failed to load PyTorch/Whisper.\n{str(e)}\n\n"
                    "This is likely a DLL issue. Try:\n"
                    "1. pip uninstall torch torchaudio -y\n"
                    "2. pip install torch torchaudio\n\n"
                    "Or use CPU-only version:\n"
                    "pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu"
                )
                return
            
            self._model = whisper.load_model("base", device=device)

            self.progress.emit("Transcribing audio...")
            result = self._model.transcribe(
                audio_path,
                language=None,
                task="transcribe",
                verbose=False
            )

            subtitles = []
            for segment in result.get("segments", []):
                text = segment["text"].strip()
                words = text.split()
                
                # Split into 1-2 word chunks with evenly distributed timing
                seg_start = segment["start"]
                seg_end = segment["end"]
                seg_duration = seg_end - seg_start
                
                if len(words) == 0:
                    continue
                
                # Create chunks of 1-2 words
                chunks = []
                i = 0
                while i < len(words):
                    # Take 1 or 2 words (prefer 2 if available)
                    chunk_size = min(2, len(words) - i)
                    chunk_text = " ".join(words[i:i+chunk_size])
                    chunks.append(chunk_text)
                    i += chunk_size
                
                # Distribute timing evenly across chunks
                chunk_duration = seg_duration / len(chunks)
                for idx, chunk in enumerate(chunks):
                    chunk_start = seg_start + (idx * chunk_duration)
                    chunk_end = chunk_start + chunk_duration
                    subtitles.append({
                        "start": chunk_start,
                        "end": chunk_end,
                        "text": chunk
                    })

            try:
                os.remove(audio_path)
            except Exception:
                pass

            self.progress.emit("Done!")
            self.finished.emit(subtitles)

        except ImportError as e:
            self.error.emit(
                f"Whisper is not installed.\n{str(e)}\n"
                "Please run: pip install openai-whisper torch torchaudio"
            )
        except Exception as e:
            tb = traceback.format_exc()
            self.error.emit(f"Transcription failed: {str(e)}\n{tb[-300:]}")

    def _extract_audio(self):
        """Extract audio from the video clip. Returns (path, error_msg)."""
        tmp_path = None
        try:
            tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            tmp_path = tmp.name
            tmp.close()

            ffmpeg = get_ffmpeg_path()
            duration = self.end_time - self.start_time
            if duration <= 0:
                return None, "Clip duration is zero or negative."

            cmd = [
                ffmpeg, "-y",
                "-ss", str(self.start_time),
                "-t", str(duration),
                "-i", self.video_path,
                "-vn", "-acodec", "pcm_s16le",
                "-ar", "16000", "-ac", "1",
                tmp_path
            ]

            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=120,
                creationflags=_SUBPROCESS_FLAGS
            )

            if result.returncode != 0:
                stderr = result.stderr[-500:] if result.stderr else "No error output"
                return None, f"FFmpeg exited with code {result.returncode}:\n{stderr}"

            if os.path.getsize(tmp_path) > 0:
                return tmp_path, ""

            return None, "FFmpeg produced an empty audio file."
        except subprocess.TimeoutExpired:
            return None, "FFmpeg timed out after 120 seconds."
        except Exception as e:
            return None, f"Exception: {str(e)}"
