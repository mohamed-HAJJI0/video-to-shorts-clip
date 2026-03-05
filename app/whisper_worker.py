import os
import subprocess
import tempfile
from PyQt6.QtCore import QThread, pyqtSignal

from app.utils import get_ffmpeg_path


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
            audio_path = self._extract_audio()
            if not audio_path:
                self.error.emit("Failed to extract audio from clip.")
                return

            self.progress.emit("Loading Whisper model (this may take a moment)...")
            import whisper
            self._model = whisper.load_model("base", device="cuda")

            self.progress.emit("Transcribing audio...")
            result = self._model.transcribe(
                audio_path,
                language=None,
                task="transcribe",
                verbose=False
            )

            subtitles = []
            for segment in result.get("segments", []):
                subtitles.append({
                    "start": segment["start"],
                    "end": segment["end"],
                    "text": segment["text"].strip()
                })

            try:
                os.remove(audio_path)
            except Exception:
                pass

            self.progress.emit("Done!")
            self.finished.emit(subtitles)

        except ImportError:
            self.error.emit(
                "Whisper is not installed. Please run:\n"
                "pip install openai-whisper torch torchaudio"
            )
        except Exception as e:
            self.error.emit(f"Transcription failed: {str(e)}")

    def _extract_audio(self):
        try:
            tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            tmp.close()
            ffmpeg = get_ffmpeg_path()
            duration = self.end_time - self.start_time
            cmd = [
                ffmpeg, "-y",
                "-ss", str(self.start_time),
                "-t", str(duration),
                "-i", self.video_path,
                "-vn", "-acodec", "pcm_s16le",
                "-ar", "16000", "-ac", "1",
                tmp.name
            ]
            subprocess.run(
                cmd, capture_output=True, timeout=120,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            if os.path.getsize(tmp.name) > 0:
                return tmp.name
            return None
        except Exception as e:
            print(f"Audio extraction error: {e}")
            return None
