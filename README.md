# OmniTool — Personal PowerSuite (v2.0)

A modular Windows desktop control center and system-tray utility built with **PySide6** and **PySide6-Fluent-Widgets** (`FluentWindow` shell) styled with a custom **Dark Neo-Brutalist** QSS theme (`#0e0e10` obsidian canvas, 6 customizable accent presets, monospace industrial status bar, `LazyView` deferred tab loading, and a thread-safe Qt `EventBus`).

OmniTool consolidates five workspaces into a single desktop application:

1. **Media Ingestion / Downloader** (`yt-dlp` + Spotipy + FFmpeg)
2. **Guardian Perimeter Defense** (LBPH Face ID + Matrix Privacy Shield + MediaPipe Gestures + Win32 Air Mouse)
3. **Live Lyrics & ESP32 Bridge** (Karaoke HUD + `ESP32-Media-Control` process bridge)
4. **AI Generative Lab** (Local ComfyUI workflow dispatcher)
5. **System Config & Theme Matrix** (Live QSS theming, paths, credentials, and backup/restore)

---

## Features & Subsystems

### 1. Media Ingestion / Downloader (`engines/media/unified_downloader.py`, `ui/views/media_view.py`)
- **Universal Input Classification (`detect_input_type`)**: Accepts YouTube video/playlist URLs, Spotify track/album/playlist URLs, raw search queries (`ytsearch1:`), and Spotify CSV export files (reads `"Track Name"` and `"Artist Name(s)"` columns).
- **Spotify Resolution**: Uses `spotipy` API credentials when configured, with a zero-key `__NEXT_DATA__` embed scraper fallback (`open.spotify.com/embed/playlist/...`) for Spotify **playlists**.
- **Concurrent Audio Extraction**: `ThreadPoolExecutor` batch engine (1–8 workers) powered by `yt-dlp` and FFmpeg postprocessing (`mp3`, `wav`, `m4a`, `flac` + metadata tagging), with configurable output directory, live progress logs, and batch cancellation (`cancel_all()`).

### 2. Guardian Perimeter Defense (`engines/guardian/guardian_service.py`, `engines/guardian/shield_overlay.py`, `ui/views/guardian_view.py`)
- **Multi-Angle Presence & Biometric Face ID**: Combines OpenCV Haar cascades (frontal face, profile face, and upper body) to prevent false locks when glancing down, plus optional 20-sample **LBPH Face ID** enrollment (`cv2.face.LBPHFaceRecognizer_create()` via `opencv-contrib-python`) saved locally to `face_id_model.yml` (gitignored).
- **Matrix Privacy Shield (`shield_overlay.py`)**: Engages automatically after a configurable absence grace period (5–60 s) or immediately via `SHIELD NOW`. Spawns a fullscreen frameless PySide6 subprocess overlay with Matrix digital rain, CRT scanlines, glass HUD, and a stdin line protocol (`STATUS`, `UNLOCK`, `FAIL`, `HIDE`). Unlocks automatically on verified Face ID or via the `ESC` bypass key.
- **MediaPipe Hand Gestures** (active when the user is present and Air Mouse is disabled; powered by `gesture_recognizer.task`):
  - `Open_Palm` → `Alt + Tab` (Switch window)
  - `Thumb_Up` → Volume Up (0.35 s cooldown)
  - `Thumb_Down` → Volume Down (0.35 s cooldown)
  - `Victory` (Peace) → Play / Pause
  - `Pointing_Up` → Next Track
  - `Closed_Fist` → Previous Track
  - `OK` (thumb + index pinch, middle + ring extended) → Mute / Unmute
  - `ILoveYou` / Horns → Toggle **Air Mouse** mode on/off (1.2 s cooldown)
- **Win32 Air Mouse (`AirMouseController`)**: Adaptive velocity smoothing, zero-drift pre-click aim stabilization, dual-threshold pinch hysteresis (`0.048` engage / `0.082` release), index+thumb tap = left click, double tap (`<0.35 s`) = double click, hold (`>0.20 s`) = drag lock, and middle+thumb pinch = right click.
- **Panic Wipe**: Confirmation-gated in UI/tray (or headless via CLI) — clears the system clipboard, sends `Ctrl+W`, and opens a configurable decoy URL (default `https://classroom.google.com`).

### 3. Live Lyrics & ESP32 Bridge (`engines/lyrics/lyrics_service.py`, `ui/views/lyrics_view.py`)
- **Synchronized Karaoke HUD**: Displays active lyric lines/words, sub-mode telemetry (`WORD` / `LINE`), and one-click clipboard copy.
- **External Bridge Architecture**: Spawns the sibling `ESP32-Media-Control/spotify_to_esp32.py` worker (configurable via `lyrics.esp32_dir` / `OMNITOOL_ESP32_DIR`), passing `ESP32_IP`, `LYRIC_OFFSET` (in seconds), and configured Spotify/Genius environment variables, and parses `[NOW PLAYING]`, `| WORD |`, `| LINE |`, and `[WORD SYNC]` stdout events into Qt UI signals.

### 4. AI Generative Lab / ComfyUI (`engines/ai/comfy_service.py`, `ui/views/ai_view.py`)
- **Node Monitoring & Control**: Polls a local ComfyUI instance (`127.0.0.1:8188` by default) via a 50 ms socket handshake + `/system_stats`, launches the local ComfyUI backend (`ai.comfy_dir` or sibling `../ComfyUI`), populates checkpoints from `/object_info/CheckpointLoaderSimple`, and opens the ComfyUI web interface.
- **Workflow Dispatch (`queue_prompt`)**: Builds a standard ComfyUI txt2img node graph (`CheckpointLoaderSimple`, `CLIPTextEncode`, `EmptyLatentImage`, `KSampler`, `VAEDecode`, `SaveImage`) from positive/negative prompts, inference steps, denoise strength, and selected checkpoint, then submits it via `POST /prompt`.

### 5. System Config & Theme Matrix (`ui/views/settings_view.py`, `core/config.py`)
- **Live Neo-Brutalist Theme Matrix**: 6 accent presets (`#d4ff00`, `#ffe600`, `#00f0ff`, `#ff2a85`, `#a78bfa`, `#ffffff`) and 4 font scales (`11px`, `13px`, `15px`, `17px`) applied live across all widgets.
- **Centralized Configuration**: Manage Spotify (`client_id`, `client_secret`, `redirect_uri`, `sp_dc`) and Genius credentials (with show/hide toggles), Download / ComfyUI / ESP32-Media-Control directory pickers, Camera index & ESP32 IP, minimize-to-tray behavior, and `config.json` export/import/reset.

---

## Keyboard Shortcuts & System Tray (`ui/main_window.py`)

| Shortcut | Action |
|---|---|
| `Ctrl+1` … `Ctrl+5` | Switch tabs (Downloader, Guardian, Live Lyrics, AI Studio, Settings) |
| `Ctrl+G` | Toggle Guardian daemon on/off |
| `Ctrl+M` | Toggle Live Lyrics tracking on/off |
| `Ctrl+D` | Focus Downloader URL/query input |
| `Ctrl+L` | Clear active log panel (`Downloader` / `Guardian`) |

- **System Tray**: Left-click or **Open OmniTool Dashboard**, **Emergency Panic Action…** (confirmation-gated), and **Quit OmniTool**.

---

## Prerequisites & External Dependencies

- **OS**: Windows 10/11 (uses Win32 `user32` pointer/input APIs, `cv2.CAP_DSHOW`, and `run.bat`).
- **Python**: Python 3.11+ (tested on Python 3.14).
- **FFmpeg**: Installed and available on system `PATH` (required by `yt-dlp` for audio extraction and metadata tagging).
- **MediaPipe Model**: `gesture_recognizer.task` is included at the repository root.
- **Optional External Integrations**:
  - `ESP32-Media-Control` (placed as a sibling folder or configured via **Settings → ESP32-Media-Control Directory**) for Live Lyrics & OLED streaming.
  - Local `ComfyUI` installation (placed as a sibling folder or configured via **Settings → ComfyUI Directory**, listening on `127.0.0.1:8188`) for AI Studio generation.

---

## Installation & Configuration

1. **Create a virtual environment and install dependencies:**
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
   *(Note: `requirements.txt` installs `opencv-contrib-python` for `cv2.face` LBPH Face ID support and `numpy`.)*

2. **Configure settings and credentials:**
   Copy `config.example.json` to `config.json` (or launch `python omni.py` once to auto-generate a clean `config.json`), then fill in your API keys and local paths in the **Settings** tab or via environment variables:
   - `SPOTIFY_CLIENT_ID` / `SPOTIPY_CLIENT_ID`
   - `SPOTIFY_CLIENT_SECRET` / `SPOTIPY_CLIENT_SECRET`
   - `SPOTIFY_REDIRECT_URI` / `SPOTIPY_REDIRECT_URI`
   - `SPOTIFY_SP_DC`
   - `GENIUS_ACCESS_TOKEN`
   - `OMNITOOL_DOWNLOAD_DIR`
   - `ESP32_IP`, `OMNITOOL_ESP32_DIR`, `OMNITOOL_ESP32_PYTHON`
   - `OMNITOOL_COMFY_DIR`, `OMNITOOL_COMFY_PYTHON`

   `config.json`, `.cache`, and `face_id_model.yml` are gitignored so credentials, OAuth tokens, and personal biometric models never enter version control.

---

## Usage

### GUI Mode
Double-click `run.bat` or run:
```powershell
python omni.py
```

### Headless CLI Mode
```powershell
# Download a YouTube URL, Spotify URL, CSV export, or search query
python omni.py dl "https://www.youtube.com/watch?v=..."
python omni.py download "lofi beats"

# Trigger emergency clipboard wipe & decoy redirect
python omni.py panic

# Show CLI help
python omni.py --help
```

### Smoke Test (Offscreen Qt)
```powershell
python test_suite.py
```

---

## Project Structure

```text
OmniTool/
├── core/
│   ├── config.py                    # Unified ConfigManager + env-var fallbacks
│   └── event_bus.py                 # Thread-safe Qt signal bus
├── engines/
│   ├── ai/
│   │   └── comfy_service.py         # ComfyUI server & /prompt workflow client
│   ├── guardian/
│   │   ├── guardian_service.py      # Face ID, Presence, MediaPipe gestures, Air Mouse
│   │   └── shield_overlay.py        # Fullscreen Matrix privacy shield subprocess
│   ├── lyrics/
│   │   └── lyrics_service.py        # ESP32-Media-Control bridge & stdout parser
│   └── media/
│       └── unified_downloader.py    # YouTube, Spotify & CSV batch downloader
├── ui/
│   ├── views/
│   │   ├── media_view.py            # Downloader workspace
│   │   ├── guardian_view.py         # Guardian Perimeter Defense workspace
│   │   ├── lyrics_view.py           # Live Lyrics & ESP32 workspace
│   │   ├── ai_view.py               # AI Generative Lab workspace
│   │   └── settings_view.py         # Theme Matrix, credentials & paths workspace
│   ├── main_window.py               # FluentWindow shell, LazyView, tray & shortcuts
│   ├── theme.py                     # Dynamic Dark Neo-Brutalist QSS generator
│   └── widgets.py                   # LogPanel, PillBadge, SectionDivider, AccentSwatch
├── config.example.json              # Sanitized configuration template
├── gesture_recognizer.task          # MediaPipe GestureRecognizer model asset
├── omni.py                          # GUI & CLI entrypoint
├── requirements.txt                 # Python dependencies
├── run.bat                          # Windows launcher
├── test_suite.py                    # Offscreen Qt & engine smoke tests
└── README.md
```
