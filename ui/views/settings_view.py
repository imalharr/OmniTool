import os
import json
import subprocess

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFileDialog,
    QScrollArea, QLabel, QPushButton, QApplication
)
from qfluentwidgets import (
    CardWidget, TitleLabel, SubtitleLabel, BodyLabel, CaptionLabel,
    LineEdit, PushButton, PrimaryPushButton, InfoBar, InfoBarPosition,
    SpinBox, SwitchButton, FluentIcon as FIF, Slider
)

from core.config import config
from ui.widgets import SectionDivider, AccentSwatch


class SettingsView(QWidget):
    """Centralised settings: Appearance, API credentials, paths, guardian, comfy."""

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setObjectName("SettingsView")
        self._pending_accent = config.get("appearance", "accent", "#d4ff00")
        self._pending_scale  = config.get("appearance", "font_scale", 13)
        self._init_ui()

    def _init_ui(self):
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        container = QWidget(scroll)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(36, 28, 36, 36)
        layout.setSpacing(22)

        title    = TitleLabel("SYSTEM CONFIG // SETTINGS", container)
        subtitle = CaptionLabel(
            "[ Visual engine, biometric hardware, cloud tokens, storage buses ]", container
        )
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # ── 1. Appearance ──────────────────────────────────────────
        layout.addWidget(SectionDivider("Visual Interface & Theme", container))
        app_card = CardWidget(container)
        a_layout = QVBoxLayout(app_card)
        a_layout.setContentsMargins(22, 20, 22, 20)
        a_layout.setSpacing(16)

        a_layout.addWidget(SubtitleLabel("Neo-Brutalist Aesthetics", app_card))
        a_layout.addWidget(CaptionLabel(
            "High-contrast tactile palettes. Changes apply immediately in real-time.", app_card
        ))

        # Accent colour
        accent_row = QHBoxLayout()
        accent_row.addWidget(BodyLabel("Accent Channel:", app_card))
        self.swatch = AccentSwatch(app_card)
        self.swatch.set_value(self._pending_accent)
        self.swatch.clicked.connect(self._on_accent_picked)
        accent_row.addWidget(self.swatch, 1)
        a_layout.addLayout(accent_row)

        # Font scale
        scale_row = QHBoxLayout()
        scale_row.setSpacing(12)
        scale_row.addWidget(BodyLabel("Scale Matrix:", app_card))
        for label, val in [("11px", 11), ("13px", 13), ("15px", 15), ("17px", 17)]:
            btn = QPushButton(label)
            btn.setFixedHeight(30)
            btn.setCheckable(True)
            btn.setChecked(val == self._pending_scale)
            btn.setToolTip(f"Set base font scale to {val}px")
            btn.clicked.connect(lambda _, v=val: self._on_scale_picked(v))
            btn.setObjectName(f"scale_{val}")
            setattr(self, f"_scale_btn_{val}", btn)
            scale_row.addWidget(btn)
        scale_row.addStretch()
        a_layout.addLayout(scale_row)

        apply_btn = PrimaryPushButton(FIF.SYNC, "APPLY THEME MATRIX", app_card)
        apply_btn.setToolTip("Re-compile and inject the active palette across all views")
        apply_btn.clicked.connect(self._apply_theme)
        a_layout.addWidget(apply_btn)

        layout.addWidget(app_card)

        # ── 2. Spotify ─────────────────────────────────────────────
        layout.addWidget(SectionDivider("Spotify Bus", container))
        spot_card = CardWidget(container)
        s_layout = QVBoxLayout(spot_card)
        s_layout.setContentsMargins(22, 20, 22, 20)
        s_layout.setSpacing(12)
        s_layout.addWidget(SubtitleLabel("Spotify Developer API", spot_card))
        s_layout.addWidget(CaptionLabel(
            "Required for downloading private playlists, metadata, and synced lyrics.", spot_card
        ))

        s_layout.addWidget(BodyLabel("Client ID:", spot_card))
        self.spot_id = LineEdit(spot_card)
        self.spot_id.setText(config.get("spotify", "client_id", ""))
        self.spot_id.setToolTip("Your Spotify app Client ID from developer.spotify.com")
        s_layout.addWidget(self.spot_id)

        s_layout.addWidget(BodyLabel("Client Secret:", spot_card))
        self.spot_secret = LineEdit(spot_card)
        self.spot_secret.setText(config.get("spotify", "client_secret", ""))
        self.spot_secret.setEchoMode(LineEdit.Password)
        self.spot_secret.setToolTip("Your Spotify app Client Secret — stored in config.json (plain text)")
        self._add_eye_toggle(s_layout, self.spot_secret, spot_card)

        s_layout.addWidget(BodyLabel("Redirect URI:", spot_card))
        self.spot_redirect = LineEdit(spot_card)
        self.spot_redirect.setText(config.get("spotify", "redirect_uri", "http://127.0.0.1:8888/callback"))
        s_layout.addWidget(self.spot_redirect)

        s_layout.addWidget(BodyLabel("SP_DC Cookie (Official Lyrics):", spot_card))
        self.spot_spdc = LineEdit(spot_card)
        self.spot_spdc.setText(config.get("spotify", "sp_dc", ""))
        self.spot_spdc.setEchoMode(LineEdit.Password)
        self.spot_spdc.setToolTip("Grants full account-level Spotify access — keep secret")
        self._add_eye_toggle(s_layout, self.spot_spdc, spot_card)

        save_spot = PushButton(FIF.SAVE, "Save Spotify Settings", spot_card)
        save_spot.setToolTip("Save Spotify credentials to config.json")
        save_spot.clicked.connect(self._save_spotify)
        s_layout.addWidget(save_spot)
        layout.addWidget(spot_card)

        # ── 3. External APIs ───────────────────────────────────────
        ext_card = CardWidget(container)
        e_layout = QVBoxLayout(ext_card)
        e_layout.setContentsMargins(22, 20, 22, 20)
        e_layout.setSpacing(12)
        e_layout.addWidget(SubtitleLabel("External Services", ext_card))
        e_layout.addWidget(BodyLabel("Genius Access Token (Lyrics Fallback):", ext_card))
        self.genius_token = LineEdit(ext_card)
        self.genius_token.setText(config.get("spotify", "genius_token", ""))
        self.genius_token.setEchoMode(LineEdit.Password)
        self.genius_token.setToolTip("Optional — used when Spotify official lyrics are unavailable")
        self._add_eye_toggle(e_layout, self.genius_token, ext_card)
        layout.addWidget(ext_card)

        # ── 4. Storage & Paths ─────────────────────────────────────
        layout.addWidget(SectionDivider("Storage & Paths", container))
        path_card = CardWidget(container)
        p_layout = QVBoxLayout(path_card)
        p_layout.setContentsMargins(22, 20, 22, 20)
        p_layout.setSpacing(12)
        p_layout.addWidget(SubtitleLabel("Download & ComfyUI Paths", path_card))

        p_layout.addWidget(BodyLabel("Default Download Directory:", path_card))
        p_row = QHBoxLayout()
        self.download_path = LineEdit(path_card)
        self.download_path.setText(
            config.get("media", "download_dir", "") or os.path.join(os.path.expanduser("~"), "Downloads", "OmniTool")
        )
        self.download_path.setToolTip("Where downloaded audio/video files will be saved")
        btn_dl = PushButton(FIF.FOLDER, "Browse", path_card)
        btn_dl.setToolTip("Pick a folder for downloads")
        btn_dl.clicked.connect(self._browse_folder)
        p_row.addWidget(self.download_path, 1)
        p_row.addWidget(btn_dl)
        p_layout.addLayout(p_row)

        p_layout.addWidget(BodyLabel("ComfyUI Directory:", path_card))
        cu_row = QHBoxLayout()
        self.comfy_path = LineEdit(path_card)
        self.comfy_path.setText(config.get("ai", "comfy_dir", ""))
        self.comfy_path.setPlaceholderText("Path to ComfyUI directory (optional)")
        self.comfy_path.setToolTip("Root folder of your ComfyUI installation")
        btn_cu = PushButton(FIF.FOLDER, "Browse", path_card)
        btn_cu.setToolTip("Pick ComfyUI root directory")
        btn_cu.clicked.connect(lambda: self._browse_any(self.comfy_path, "ComfyUI Root"))
        cu_row.addWidget(self.comfy_path, 1)
        cu_row.addWidget(btn_cu)
        p_layout.addLayout(cu_row)

        p_layout.addWidget(BodyLabel("ESP32-Media-Control Directory:", path_card))
        esp_row = QHBoxLayout()
        self.esp32_path = LineEdit(path_card)
        self.esp32_path.setText(config.get("lyrics", "esp32_dir", ""))
        self.esp32_path.setPlaceholderText("Path to ESP32-Media-Control directory (optional)")
        self.esp32_path.setToolTip("Root folder of your ESP32-Media-Control project")
        btn_esp = PushButton(FIF.FOLDER, "Browse", path_card)
        btn_esp.setToolTip("Pick ESP32-Media-Control root directory")
        btn_esp.clicked.connect(lambda: self._browse_any(self.esp32_path, "ESP32-Media-Control Root"))
        esp_row.addWidget(self.esp32_path, 1)
        esp_row.addWidget(btn_esp)
        p_layout.addLayout(esp_row)

        save_paths = PushButton(FIF.SAVE, "Save Paths", path_card)
        save_paths.setToolTip("Save directory settings to config.json")
        save_paths.clicked.connect(self._save_paths)
        p_layout.addWidget(save_paths)
        layout.addWidget(path_card)

        # ── 5. Hardware ────────────────────────────────────────────
        layout.addWidget(SectionDivider("Hardware", container))
        hw_card = CardWidget(container)
        h_layout = QVBoxLayout(hw_card)
        h_layout.setContentsMargins(22, 20, 22, 20)
        h_layout.setSpacing(12)
        h_layout.addWidget(SubtitleLabel("Camera & ESP32", hw_card))

        cam_row = QHBoxLayout()
        cam_row.addWidget(BodyLabel("Camera Index:", hw_card))
        self.cam_spin = SpinBox(hw_card)
        self.cam_spin.setRange(0, 8)
        self.cam_spin.setValue(config.get("guardian", "camera_index", 0))
        self.cam_spin.setToolTip("0 = default webcam, 1+ for USB cameras")
        cam_row.addWidget(self.cam_spin)
        cam_row.addStretch()
        h_layout.addLayout(cam_row)

        h_layout.addWidget(BodyLabel("ESP32 IP Address:", hw_card))
        self.esp_ip = LineEdit(hw_card)
        self.esp_ip.setText(config.get("lyrics", "esp32_ip", ""))
        self.esp_ip.setPlaceholderText("192.168.x.x")
        self.esp_ip.setToolTip("Local IP of your ESP32 OLED display")

        save_hw = PushButton(FIF.SAVE, "Save Hardware Settings", hw_card)
        save_hw.setToolTip("Save camera and ESP32 settings to config.json")
        save_hw.clicked.connect(self._save_hardware)
        h_layout.addWidget(self.esp_ip)
        h_layout.addWidget(save_hw)
        layout.addWidget(hw_card)

        # ── 6. App Preferences ─────────────────────────────────────
        layout.addWidget(SectionDivider("App Preferences", container))
        pref_card = CardWidget(container)
        pr_layout = QVBoxLayout(pref_card)
        pr_layout.setContentsMargins(22, 20, 22, 20)
        pr_layout.setSpacing(14)
        pr_layout.addWidget(SubtitleLabel("Startup & Behaviour", pref_card))

        tray_row = QHBoxLayout()
        tray_row.addWidget(BodyLabel("Minimise to tray on close:", pref_card))
        self.tray_switch = SwitchButton(pref_card)
        self.tray_switch.setChecked(config.get("app", "minimize_to_tray", True))
        self.tray_switch.setToolTip("When off, closing the window exits OmniTool completely")
        tray_row.addWidget(self.tray_switch)
        tray_row.addStretch()
        pr_layout.addLayout(tray_row)

        # Config export/import/reset
        cfg_row = QHBoxLayout()
        btn_export = PushButton(FIF.SAVE, "Export config.json", pref_card)
        btn_export.setToolTip("Save a backup copy of your settings file")
        btn_export.clicked.connect(self._export_config)

        btn_import = PushButton(FIF.FOLDER, "Import config.json", pref_card)
        btn_import.setToolTip("Load settings from a previously exported config file")
        btn_import.clicked.connect(self._import_config)

        btn_reset = PushButton(FIF.DELETE, "Reset to Defaults", pref_card)
        btn_reset.setToolTip("Wipe all config and restore factory defaults")
        btn_reset.setStyleSheet(
            "QPushButton { color: #ff3737; border-color: rgba(255,55,55,60); }"
            "QPushButton:hover { border-color: #ff3737; background: rgba(255,55,55,18); }"
        )
        btn_reset.clicked.connect(self._reset_config)

        save_pref = PushButton(FIF.SAVE, "Save Preferences", pref_card)
        save_pref.setToolTip("Save startup and behaviour preferences")
        save_pref.clicked.connect(self._save_preferences)

        cfg_row.addWidget(btn_export)
        cfg_row.addWidget(btn_import)
        cfg_row.addWidget(btn_reset)
        cfg_row.addStretch()
        cfg_row.addWidget(save_pref)
        pr_layout.addLayout(cfg_row)
        layout.addWidget(pref_card)

        layout.addStretch()
        scroll.setWidget(container)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

    # ── Helpers ────────────────────────────────────────────────────
    def _add_eye_toggle(self, parent_layout, field, parent_widget):
        """Add an inline row with the field + show/hide toggle button."""
        row = QHBoxLayout()
        btn = QPushButton("show", parent_widget)
        btn.setFixedWidth(46)
        btn.setFixedHeight(34)
        btn.setToolTip("Toggle field visibility")
        btn.setStyleSheet(
            "QPushButton { background: transparent; color: #5a8a9a; "
            "border: 1px solid rgba(0,160,140,40); border-radius: 5px; font-size: 11px; }"
            "QPushButton:hover { color: #00ffe7; border-color: rgba(0,255,231,80); }"
        )
        def toggle(_, f=field, b=btn):
            if f.echoMode() == LineEdit.Password:
                f.setEchoMode(LineEdit.Normal)
                b.setText("hide")
            else:
                f.setEchoMode(LineEdit.Password)
                b.setText("show")
        btn.clicked.connect(toggle)
        row.addWidget(field, 1)
        row.addWidget(btn)
        parent_layout.addLayout(row)

    # ── Theme ──────────────────────────────────────────────────────
    def _on_accent_picked(self, color: str):
        self._pending_accent = color

    def _on_scale_picked(self, val: int):
        self._pending_scale = val
        for v in (11, 13, 15, 17):
            btn = getattr(self, f"_scale_btn_{v}", None)
            if btn:
                btn.setChecked(v == val)

    def _apply_theme(self):
        from ui.theme import build_qss
        config.set("appearance", "accent",     self._pending_accent)
        config.set("appearance", "font_scale", self._pending_scale)
        app = QApplication.instance()
        if app:
            app.setStyleSheet(build_qss(self._pending_accent, self._pending_scale))
        InfoBar.success(
            "Theme Applied",
            f"Accent: {self._pending_accent}  •  Font: {self._pending_scale}px",
            parent=self, duration=2500
        )

    # ── Save helpers ───────────────────────────────────────────────
    def _save_spotify(self):
        config.set("spotify", "client_id",     self.spot_id.text().strip())
        config.set("spotify", "client_secret", self.spot_secret.text().strip())
        config.set("spotify", "redirect_uri",  self.spot_redirect.text().strip())
        config.set("spotify", "sp_dc",         self.spot_spdc.text().strip())
        config.set("spotify", "genius_token",  self.genius_token.text().strip())
        InfoBar.success("Spotify Saved", "Credentials updated.", parent=self, duration=2000)

    def _save_paths(self):
        config.set("media", "download_dir", self.download_path.text().strip())
        config.set("ai",    "comfy_dir",    self.comfy_path.text().strip())
        config.set("lyrics", "esp32_dir",   self.esp32_path.text().strip())
        InfoBar.success("Paths Saved", "", parent=self, duration=2000)

    def _save_hardware(self):
        config.set("guardian", "camera_index", self.cam_spin.value())
        config.set("lyrics",   "esp32_ip",     self.esp_ip.text().strip())
        InfoBar.success("Hardware Settings Saved", "", parent=self, duration=2000)

    def _save_preferences(self):
        config.set("app", "minimize_to_tray", self.tray_switch.isChecked())
        InfoBar.success("Preferences Saved", "", parent=self, duration=2000)

    # ── Browse helpers ─────────────────────────────────────────────
    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Download Folder")
        if folder:
            self.download_path.setText(folder)

    def _browse_any(self, field: LineEdit, title: str):
        folder = QFileDialog.getExistingDirectory(self, title)
        if folder:
            field.setText(folder)

    # ── Config export / import / reset ────────────────────────────
    def _export_config(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Config", "omnitool_config_backup.json", "JSON (*.json)"
        )
        if not path:
            return
        try:
            import shutil
            config.save()
            cfg_src = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                "config.json"
            )
            shutil.copy2(cfg_src, path)
            InfoBar.success("Config Exported", path, parent=self, duration=3000)
        except Exception as e:
            InfoBar.error("Export Failed", str(e), parent=self, duration=4000)

    def _import_config(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Config", "", "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                json.load(f)   # validate JSON
            cfg_dst = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                "config.json"
            )
            import shutil
            shutil.copy2(path, cfg_dst)
            InfoBar.success("Config Imported", "Restart OmniTool to apply.", parent=self, duration=4000)
        except Exception as e:
            InfoBar.error("Import Failed", str(e), parent=self, duration=4000)

    def _reset_config(self):
        from qfluentwidgets import MessageBox
        dlg = MessageBox(
            "Reset to Defaults",
            "This will erase ALL settings including API keys. Continue?",
            self
        )
        if dlg.exec():
            cfg_path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                "config.json"
            )
            try:
                os.remove(cfg_path)
                InfoBar.warning("Config Reset", "Restart OmniTool to apply defaults.", parent=self, duration=5000)
            except Exception as e:
                InfoBar.error("Reset Failed", str(e), parent=self, duration=4000)

