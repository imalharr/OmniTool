import os
import sys
import subprocess
import threading
from core.config import config
from core.event_bus import events


class LyricsService:
    """
    Manages the word-by-word forced-alignment lyrics worker
    and streams synchronized word/line telemetry directly to the ESP32 OLED display.
    """

    def __init__(self):
        self.is_running = False
        self.process = None
        self._reader_thread = None
        self._stop_event = threading.Event()

    def _get_esp32_dir(self) -> str:
        cfg_dir = config.get("lyrics", "esp32_dir", "")
        if cfg_dir:
            return os.path.expanduser(cfg_dir)
        sibling = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "ESP32-Media-Control")
        )
        if os.path.isfile(os.path.join(sibling, "spotify_to_esp32.py")):
            return sibling
        return ""

    def _get_esp32_python(self, esp32_dir: str) -> str:
        cfg_py = config.get("lyrics", "esp32_python", "")
        if cfg_py:
            return os.path.expanduser(cfg_py)
        if esp32_dir:
            candidates = [
                os.path.join(esp32_dir, "venv311", "Scripts", "python.exe"),
                os.path.join(esp32_dir, ".venv", "Scripts", "python.exe"),
                os.path.join(esp32_dir, "venv", "Scripts", "python.exe"),
                os.path.join(esp32_dir, "venv311", "bin", "python"),
                os.path.join(esp32_dir, ".venv", "bin", "python"),
                os.path.join(esp32_dir, "venv", "bin", "python"),
            ]
            for path in candidates:
                if os.path.isfile(path):
                    return path
        return sys.executable

    def start(self):
        if self.is_running:
            return
        self.is_running = True
        self._stop_event.clear()

        esp_ip = config.get("lyrics", "esp32_ip", "") or ""
        offset = str(config.get("lyrics", "lyric_offset", 0.3))

        env = os.environ.copy()
        if esp_ip:
            env["ESP32_IP"] = esp_ip
        env["LYRIC_OFFSET"] = offset
        env["PYTHONUNBUFFERED"] = "1"

        # Forward configured Spotify & Genius credentials to child bridge process
        cred_map = [
            ("spotify", "client_id", ("SPOTIPY_CLIENT_ID", "SPOTIFY_CLIENT_ID")),
            ("spotify", "client_secret", ("SPOTIPY_CLIENT_SECRET", "SPOTIFY_CLIENT_SECRET")),
            ("spotify", "redirect_uri", ("SPOTIPY_REDIRECT_URI", "SPOTIFY_REDIRECT_URI")),
            ("spotify", "sp_dc", ("SPOTIFY_SP_DC",)),
            ("spotify", "genius_token", ("GENIUS_ACCESS_TOKEN",)),
        ]
        for section, key, env_names in cred_map:
            val = config.get(section, key, "")
            if val:
                for env_name in env_names:
                    env.setdefault(env_name, val)

        esp32_dir = self._get_esp32_dir()
        esp32_python = self._get_esp32_python(esp32_dir)

        if (
            esp32_dir
            and os.path.isfile(os.path.join(esp32_dir, "spotify_to_esp32.py"))
            and os.path.isfile(esp32_python)
        ):
            try:
                # Launch word-by-word alignment worker
                self.process = subprocess.Popen(
                    [esp32_python, "-u", "spotify_to_esp32.py"],
                    cwd=esp32_dir,
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
                )
                self._reader_thread = threading.Thread(target=self._read_output, daemon=True)
                self._reader_thread.start()
                return
            except Exception as e:
                print(f"[LyricsService] Failed to start ESP32 lyrics worker: {e}")

        self.is_running = False
        events.lyric_line_updated.emit(
            "ESP32-Media-Control not found (set lyrics.esp32_dir in Settings)", ""
        )

    def stop(self):
        self.is_running = False
        self._stop_event.set()
        if self.process:
            try:
                subprocess.run(f"taskkill /F /T /PID {self.process.pid}", shell=True, capture_output=True)
            except Exception:
                pass
            self.process = None

    def _read_output(self):
        """Pipes stdout from venv311 spotify_to_esp32.py directly into Qt UI events."""
        if not self.process or not self.process.stdout:
            return

        for line in iter(self.process.stdout.readline, ''):
            if self._stop_event.is_set():
                break
            line = line.strip()
            if not line:
                continue

            # Track detection: [NOW PLAYING] Title - Artist
            if "[NOW PLAYING]" in line:
                track_str = line.split("[NOW PLAYING]", 1)[1].strip()
                if " - " in track_str:
                    parts = track_str.split(" - ", 1)
                    title, artist = parts[0].strip(), parts[1].strip()
                else:
                    title, artist = track_str, "Unknown"

                events.track_changed.emit({
                    "title": title,
                    "artist": artist,
                    "album": ""
                })

            # Word-by-word or Line lyric output: mm:ss | WORD | word_text
            elif " | WORD | " in line or " | LINE | " in line:
                parts = line.split(" | ")
                if len(parts) >= 3:
                    mode = parts[1].strip()
                    lyric_text = parts[2].strip()
                    sub = f"Mode: {mode} (Word-by-word synced)" if mode == "WORD" else "Mode: LINE (Waiting for alignment)"
                    events.lyric_line_updated.emit(lyric_text, sub)

            # Alignment finished notification
            elif "[WORD SYNC]" in line:
                events.toast_requested.emit("Word Sync", line.replace("[WORD SYNC]", "").strip(), "info")

        if self.process:
            self.process.stdout.close()

lyrics_service = LyricsService()
