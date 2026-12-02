import copy
import json
import os
import atexit
import threading
from pathlib import Path

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.json"

_ENV_FALLBACKS = {
    ("spotify", "client_id"): ("SPOTIFY_CLIENT_ID", "SPOTIPY_CLIENT_ID"),
    ("spotify", "client_secret"): ("SPOTIFY_CLIENT_SECRET", "SPOTIPY_CLIENT_SECRET"),
    ("spotify", "redirect_uri"): ("SPOTIFY_REDIRECT_URI", "SPOTIPY_REDIRECT_URI"),
    ("spotify", "sp_dc"): ("SPOTIFY_SP_DC",),
    ("spotify", "genius_token"): ("GENIUS_ACCESS_TOKEN",),
    ("media", "download_dir"): ("OMNITOOL_DOWNLOAD_DIR",),
    ("lyrics", "esp32_ip"): ("ESP32_IP",),
    ("lyrics", "esp32_dir"): ("OMNITOOL_ESP32_DIR",),
    ("lyrics", "esp32_python"): ("OMNITOOL_ESP32_PYTHON",),
    ("ai", "comfy_dir"): ("OMNITOOL_COMFY_DIR",),
    ("ai", "comfy_python"): ("OMNITOOL_COMFY_PYTHON",),
}

DEFAULT_CONFIG = {
    # Media Downloader Settings
    "media": {
        "download_dir": str(Path.home() / "Downloads" / "OmniTool"),
        "audio_format": "mp3",
        "audio_quality": "192",
        "concurrency": 3,
        "retry_attempts": 3
    },
    # Spotify API & Token settings (configure in Settings or via environment variables)
    "spotify": {
        "client_id": "",
        "client_secret": "",
        "redirect_uri": "http://127.0.0.1:8888/callback",
        "sp_dc": "",
        "genius_token": ""
    },
    # Guardian Privacy & Security Settings
    "guardian": {
        "camera_index": 0,
        "gestures_enabled": True,
        "face_presence_lock": True,
        "face_id_enabled": True,
        "face_timeout_sec": 10.0,
        "face_match_threshold": 70.0,
        "face_lock_enabled": False,
        "panic_url": "https://classroom.google.com",
        "bypass_key": "esc",
        "cooldown_seconds": 1.2,
        "air_mouse_enabled": False,
        "air_mouse_smoothing": 0.65,
        "air_mouse_speed": 1.25
    },
    # ESP32 & Lyrics Display Settings
    "lyrics": {
        "esp32_ip": "",
        "esp32_dir": "",
        "esp32_python": "",
        "lyric_offset": 0.3,
        "stream_to_esp32": False,
        "show_desktop_hud": True
    },
    # AI ComfyUI Settings
    "ai": {
        "comfy_server_address": "127.0.0.1:8188",
        "comfy_dir": "",
        "comfy_python": "",
        "default_checkpoint": "",
        "denoise_strength": 0.75,
        "inference_steps": 15,
        "pos_prompt": "high quality photo, detailed, masterpiece, 8k",
        "neg_prompt": "blurry, distorted, low quality, artifacts, watermark"
    },
    # Appearance & Theme Matrix
    "appearance": {
        "accent": "#d4ff00",
        "font_scale": 13
    },
    # Application Preferences
    "app": {
        "minimize_to_tray": True
    }
}

class ConfigManager:
    """Manages reading and writing unified OmniTool settings with debounced persistence."""
    def __init__(self, config_path=DEFAULT_CONFIG_PATH):
        self.config_path = Path(config_path)
        self._lock = threading.Lock()
        self._save_timer = None
        self._dirty = False
        self.data = self._load()
        atexit.register(self.flush)

    def _load(self):
        if not self.config_path.exists():
            defaults = copy.deepcopy(DEFAULT_CONFIG)
            self._save_defaults(defaults)
            return defaults
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                return self._deep_merge(DEFAULT_CONFIG, loaded)
        except Exception as e:
            print(f"[ConfigManager] Warning: Failed to load {self.config_path}: {e}")
            return copy.deepcopy(DEFAULT_CONFIG)

    def _deep_merge(self, base, override):
        res = copy.deepcopy(base)
        for k, v in override.items():
            if k in res and isinstance(res[k], dict) and isinstance(v, dict):
                res[k] = self._deep_merge(res[k], v)
            else:
                res[k] = v
        return res

    def _save_defaults(self, data):
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)

    def save(self):
        """Immediately saves in-memory configuration to disk."""
        with self._lock:
            if self._save_timer:
                self._save_timer.cancel()
                self._save_timer = None
            self._do_save()

    def _do_save(self):
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=4)
            self._dirty = False
        except Exception as e:
            print(f"[ConfigManager] Error saving config: {e}")

    def flush(self):
        """Ensure all pending debounced writes are committed to disk."""
        with self._lock:
            had_timer = self._save_timer is not None
            if self._save_timer:
                self._save_timer.cancel()
                self._save_timer = None
            if self._dirty or had_timer:
                self._do_save()

    def get(self, section, key=None, default=None):
        if key is None:
            return self.data.get(section, default)
        val = self.data.get(section, {}).get(key, None)
        if val in (None, ""):
            for env_name in _ENV_FALLBACKS.get((section, key), ()):
                env_val = os.environ.get(env_name, "").strip()
                if env_val:
                    return env_val
            return default if val is None else val
        return val

    def set(self, section, key, value, immediate=False):
        """
        Updates in-memory configuration immediately.
        Debounces disk persistence by 350ms to keep UI interactions fluid.
        """
        if section not in self.data:
            self.data[section] = {}
        self.data[section][key] = value
        self._dirty = True

        if immediate:
            self.save()
            return

        with self._lock:
            if self._save_timer:
                self._save_timer.cancel()
            self._save_timer = threading.Timer(0.35, self._do_save)
            self._save_timer.daemon = True
            self._save_timer.start()

# Global singleton
config = ConfigManager()
