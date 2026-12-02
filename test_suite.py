import sys
import os

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

# Ensure omnitool is on path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_imports():
    print("[1/5] Testing Core Configuration...")
    import tempfile
    from pathlib import Path
    from core.config import config, ConfigManager, DEFAULT_CONFIG
    assert config.get("media", "audio_format") == "mp3", "Config failed to load defaults"
    assert DEFAULT_CONFIG["spotify"]["client_id"] == "", "DEFAULT_CONFIG must not contain hardcoded secrets"
    assert DEFAULT_CONFIG["spotify"]["client_secret"] == "", "DEFAULT_CONFIG must not contain hardcoded secrets"
    assert DEFAULT_CONFIG["spotify"]["sp_dc"] == "", "DEFAULT_CONFIG must not contain hardcoded secrets"
    assert DEFAULT_CONFIG["spotify"]["genius_token"] == "", "DEFAULT_CONFIG must not contain hardcoded secrets"
    assert DEFAULT_CONFIG["lyrics"]["esp32_ip"] == "", "DEFAULT_CONFIG must not contain hardcoded LAN IP"
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_cfg_path = Path(tmpdir) / "config.json"
        cm = ConfigManager(config_path=tmp_cfg_path)
        assert tmp_cfg_path.exists(), "ConfigManager should create default config when absent"
        assert cm._dirty is False, "Fresh ConfigManager should not be dirty"
        os.environ["OMNITOOL_COMFY_DIR"] = "/tmp/comfy_env_test"
        try:
            assert cm.get("ai", "comfy_dir") == "/tmp/comfy_env_test", "Env fallback failed"
        finally:
            os.environ.pop("OMNITOOL_COMFY_DIR", None)
    print("  [OK] Core config initialized and sanitized defaults/env fallbacks verified.")

    print("[2/5] Testing Media Engine...")
    from engines.media.unified_downloader import media_engine
    yt_type = media_engine.detect_input_type("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert yt_type == "youtube_video", f"Expected youtube_video, got {yt_type}"
    sp_type = media_engine.detect_input_type("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M")
    assert sp_type == "spotify_playlist", f"Expected spotify_playlist, got {sp_type}"
    assert hasattr(media_engine, "cancel_all"), "UnifiedMediaEngine must expose cancel_all()"
    print("  [OK] Media Engine input classification and cancel_all() verified.")

    print("[3/5] Testing Guardian Service...")
    from engines.guardian.guardian_service import guardian_service
    assert not guardian_service.is_running, "Guardian should not be running before started"
    print("  [OK] Guardian Service initialized successfully.")

    print("[4/5] Testing Lyrics Service & Comfy Service...")
    from engines.lyrics.lyrics_service import lyrics_service
    from engines.ai.comfy_service import comfy_service
    assert hasattr(comfy_service, "queue_prompt"), "ComfyService must expose queue_prompt()"
    assert hasattr(lyrics_service, "_get_esp32_dir"), "LyricsService must resolve esp32_dir dynamically"
    print(f"  [OK] ComfyUI server address: {comfy_service.server_address}")
    print("  [OK] Lyrics service and ComfyUI contracts ready.")

    print("[5/5] Testing UI Component Instantiation (Offscreen Qt)...")
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv)

    from ui.main_window import MainWindow
    window = MainWindow()
    assert window.media_view is not None
    assert window.guardian_view.get_instance() is not None
    assert window.lyrics_view.get_instance() is not None
    assert window.ai_view.get_instance() is not None
    assert window.settings_view.get_instance() is not None

    # Exercise PillBadge.set via air mouse toggle without leaving config dirty
    was_dirty = config._dirty
    prev_air = config.get("guardian", "air_mouse_enabled", False)
    window.guardian_view.get_instance()._on_air_mouse_toggled(True)
    window.guardian_view.get_instance()._on_air_mouse_toggled(False)
    window.guardian_view.get_instance()._on_air_mouse_toggled(bool(prev_air))
    config._dirty = was_dirty
    if config._save_timer:
        config._save_timer.cancel()
        config._save_timer = None

    # Exercise MediaView cancel_all wiring
    window.media_view._cancel_download()

    print("  [OK] All 5 Fluent views (including LazyView instances) instantiated and verified!")

    print("\n==========================================")
    print("ALL TESTS PASSED! OmniTool is ready.")
    print("==========================================")

if __name__ == "__main__":
    test_imports()
