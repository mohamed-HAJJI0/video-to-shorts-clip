# Movie Clip Editor — TikTok Clip Maker

A desktop application to import movies, create TikTok-format (9:16) clips with titles, AI-generated subtitles, and background music, then export them in HD using GPU acceleration.

---

## Features

- **Import any video** — drag-and-drop or file picker (mp4, mkv, avi, mov, etc.)
- **Unlimited clips** — set start/end time for each clip
- **TikTok format** — 1080×1920 vertical output with adjustable scale and position
- **Title overlay** — customizable font, size, bold/italic, light gray with dark stroke
- **AI subtitles** — auto-generated with OpenAI Whisper (runs locally on GPU)
- **Edit subtitles** — fix any line, adjust timing
- **Subtitle animation** — one line at a time with fade-out
- **Music library** — drag-and-drop multiple tracks, assign per clip, volume control
- **HD export** — H.264 NVENC GPU encoding, progress dashboard per clip
- **Installable** — can be packaged as standalone .exe with PyInstaller

---

## Requirements

### Software
- **Python 3.11+**
- **FFmpeg** (must be in PATH or installed to `C:\ffmpeg\bin\`)
- **mpv** (libmpv DLL — `mpv-2.dll` must be in PATH or system)
- **NVIDIA GPU** with CUDA support (for Whisper + NVENC encoding)

### Install FFmpeg
1. Download from https://www.gyan.dev/ffmpeg/builds/ (get the "full" build)
2. Extract to `C:\ffmpeg\`
3. Add `C:\ffmpeg\bin` to your system PATH

### Install mpv (libmpv)
1. Download mpv from https://mpv.io/installation/ or https://sourceforge.net/projects/mpv-player-windows/
2. Place `mpv-2.dll` (or `libmpv-2.dll`) in your system PATH or project folder

---

## Setup

```bash
# Clone or download this project
cd "movies video making"

# Create virtual environment (recommended)
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install PyTorch with CUDA (for Whisper GPU acceleration)
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
```

---

## Run

```bash
python main.py
```

---

## Usage

1. **Import a movie** — click "Import Movie" or drag a video file into the window
2. **Add clips** — click "+ Add Clip" in the left sidebar
3. **Set time range** — adjust start/end time in the Clip Settings tab
4. **Preview** — click "Preview Clip" to watch your clip, or "Full Movie" for the whole video
5. **Adjust scale** — use the scale slider to resize the video within the TikTok frame
6. **Add title** — type a title, pick font and style
7. **Generate subtitles** — go to Subtitles tab, click "Generate Subtitles (AI)"
8. **Edit subtitles** — click any cell in the subtitle table to fix text or timing
9. **Add music** — go to Music tab, drag-drop audio files, then "Assign to Selected Clip"
10. **Export** — go to Export tab, choose output folder, click "Export All Clips"
11. **Monitor progress** — each clip shows its stage and percentage

---

## Build Standalone .exe

```bash
pyinstaller build.spec
```

The built app will be in `dist/MovieClipEditor/`.

---

## Troubleshooting

- **"mpv not found"** — make sure `mpv-2.dll` or `libmpv-2.dll` is in PATH
- **"ffmpeg not found"** — make sure FFmpeg is installed and in PATH
- **Whisper fails** — ensure CUDA-compatible PyTorch is installed: `pip install torch --index-url https://download.pytorch.org/whl/cu121`
- **NVENC not available** — the app falls back to CPU encoding (libx264) if no NVIDIA GPU is detected
