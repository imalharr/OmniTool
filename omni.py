#!/usr/bin/env python3
"""
OmniTool — Unified Personal PowerSuite
Main Application Entry Point (GUI & CLI)
"""

import sys
import os

# Add omnitool root directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

def run_cli(args):
    """Headless CLI mode for quick terminal tasks."""
    cmd = args[1]
    if cmd in ("dl", "download") and len(args) > 2:
        from engines.media.unified_downloader import media_engine
        target = args[2]
        print(f"[OmniTool CLI] Downloading: {target}")
        input_type = media_engine.detect_input_type(target)
        if input_type == "csv":
            items = media_engine.parse_spotify_csv(target)
        elif "spotify" in input_type:
            items = media_engine.get_spotify_tracks(target)
        else:
            items = [target]
        if items:
            media_engine.start_batch_download(items, wait=True)
        else:
            print("[OmniTool CLI] No tracks found to download.")
    elif cmd == "panic":
        from engines.guardian.guardian_service import guardian_service
        print("[OmniTool CLI] Triggering panic action...")
        guardian_service.trigger_panic_action()
    else:
        print("OmniTool CLI Commands:")
        print("  omni dl <url/query/csv>   Download media via command line")
        print("  omni panic                Emergency clipboard wipe & decoy switch")

def run_gui():
    """Launches the modern hacker-glass Fluent desktop interface."""
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app.setApplicationName("OmniTool")
    app.setOrganizationName("MalharTech")

    # Apply dynamic Neo-Brutalist stylesheet with user preferences
    from core.config import config
    from ui.theme import build_qss
    accent = config.get("appearance", "accent", "#d4ff00")
    font_scale = config.get("appearance", "font_scale", 13)
    app.setStyleSheet(build_qss(accent, font_scale))

    from ui.main_window import MainWindow
    window = MainWindow()
    window.show()

    sys.exit(app.exec())

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("dl", "download", "panic", "--help"):
        run_cli(sys.argv)
    else:
        run_gui()
