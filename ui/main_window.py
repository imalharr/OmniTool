import sys
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon, QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QSystemTrayIcon, QMenu, QStatusBar, QLabel, QMessageBox,
    QWidget, QHBoxLayout, QVBoxLayout
)
from qfluentwidgets import (
    FluentWindow, NavigationItemPosition, FluentIcon as FIF,
    setTheme, Theme
)

from ui.views.media_view import MediaView
from core.config import config
from core.event_bus import events


class LazyView(QWidget):
    """
    Zero-cost view placeholder.
    Defers importing and instantiating heavy sub-views until the tab is first opened.
    """
    def __init__(self, object_name: str, factory, parent=None):
        super().__init__(parent)
        self.setObjectName(object_name)
        self._factory = factory
        self._instance = None
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)

    def get_instance(self):
        if self._instance is None:
            self._instance = self._factory()
            self._layout.addWidget(self._instance)
        return self._instance

    def showEvent(self, event):
        self.get_instance()
        super().showEvent(event)

    def __getattr__(self, name):
        if name in ("_factory", "_instance", "_layout"):
            raise AttributeError(name)
        inst = self.get_instance()
        return getattr(inst, name)


class MainWindow(FluentWindow):
    """OmniTool PowerSuite — Dark Neo-Brutalist desktop workspace."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("OMNITOOL // POWER-SUITE [v2.0]")
        self.resize(1140, 780)
        self.setMinimumSize(940, 640)

        setTheme(Theme.DARK)
        self.stackedWidget.setAnimationEnabled(False)

        # Industrial sidebar navigation panel
        self.navigationInterface.setStyleSheet("""
            QWidget {
                background-color: #0c0c0e;
                border-right: 2px solid #27272a;
            }
        """)

        # Sub-views (Landing tab initialized upfront; secondary views loaded lazily)
        self.media_view    = MediaView(self)
        self.guardian_view = LazyView("GuardianView", self._create_guardian_view, self)
        self.lyrics_view   = LazyView("LyricsView", self._create_lyrics_view, self)
        self.ai_view       = LazyView("AiView", self._create_ai_view, self)
        self.settings_view = LazyView("SettingsView", self._create_settings_view, self)

        self._init_navigation()
        self._init_status_bar()
        self._init_tray()
        self._init_shortcuts()
        self._connect_status_signals()

    def _create_guardian_view(self):
        from ui.views.guardian_view import GuardianView
        return GuardianView(self)

    def _create_lyrics_view(self):
        from ui.views.lyrics_view import LyricsView
        return LyricsView(self)

    def _create_ai_view(self):
        from ui.views.ai_view import AiView
        return AiView(self)

    def _create_settings_view(self):
        from ui.views.settings_view import SettingsView
        return SettingsView(self)

    # ── Navigation ─────────────────────────────────────────────────
    def _init_navigation(self):
        self.addSubInterface(self.media_view,    FIF.DOWNLOAD, "Downloader",  NavigationItemPosition.TOP)
        self.addSubInterface(self.guardian_view, FIF.CAMERA,   "Guardian",    NavigationItemPosition.TOP)
        self.addSubInterface(self.lyrics_view,   FIF.MUSIC,    "Live Lyrics", NavigationItemPosition.TOP)
        self.addSubInterface(self.ai_view,       FIF.PALETTE,  "AI Studio",   NavigationItemPosition.TOP)
        self.addSubInterface(self.settings_view, FIF.SETTING,  "Settings",    NavigationItemPosition.BOTTOM)

    # ── Status bar (Industrial Hardware Rack Strip) ────────────────
    def _init_status_bar(self):
        self._status = QWidget(self)
        self._status.setFixedHeight(30)
        self._status.setStyleSheet("""
            QWidget {
                background: #141418;
                border-top: 2px solid #27272a;
            }
        """)
        sb_layout = QHBoxLayout(self._status)
        sb_layout.setContentsMargins(8, 2, 8, 2)
        sb_layout.setSpacing(6)

        self._dim_cell = (
            "color: #71717a; background: #0c0c0e; border: 1px solid #27272a; "
            "border-radius: 2px; padding: 2px 10px; font-family: Consolas, monospace; "
            "font-size: 11px; font-weight: bold; letter-spacing: 0.5px;"
        )
        self._active_cell = (
            "color: #000000; background: #d4ff00; border: 1px solid #d4ff00; "
            "border-radius: 2px; padding: 2px 10px; font-family: Consolas, monospace; "
            "font-size: 11px; font-weight: 900; letter-spacing: 0.5px;"
        )

        self._sb_guardian = QLabel("[ GUARDIAN: OFF ]", self._status)
        self._sb_guardian.setStyleSheet(self._dim_cell)

        self._sb_lyrics = QLabel("[ LYRICS: OFF ]", self._status)
        self._sb_lyrics.setStyleSheet(self._dim_cell)

        self._sb_ai = QLabel("[ AI: OFFLINE ]", self._status)
        self._sb_ai.setStyleSheet(self._dim_cell)

        self._sb_clock = QLabel("", self._status)
        self._sb_clock.setStyleSheet(
            "color: #d4ff00; background: #0c0c0e; border: 1px solid #27272a; "
            "border-radius: 2px; padding: 2px 10px; font-family: Consolas, monospace; "
            "font-size: 11px; font-weight: 900; letter-spacing: 1px;"
        )

        sb_layout.addWidget(self._sb_guardian)
        sb_layout.addWidget(self._sb_lyrics)
        sb_layout.addWidget(self._sb_ai)
        sb_layout.addStretch(1)
        sb_layout.addWidget(self._sb_clock)

        self.widgetLayout.removeWidget(self.stackedWidget)
        vbox = QVBoxLayout()
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)
        vbox.addWidget(self.stackedWidget, 1)
        vbox.addWidget(self._status)
        self.widgetLayout.addLayout(vbox)

        clock_timer = QTimer(self)
        clock_timer.timeout.connect(self._tick_clock)
        clock_timer.start(1000)
        self._tick_clock()

        ai_timer = QTimer(self)
        ai_timer.timeout.connect(self._update_ai_status)
        ai_timer.start(6000)

    def _tick_clock(self):
        self._sb_clock.setText(f"[ {datetime.now().strftime('%H:%M:%S')} ]")

    def _update_ai_status(self):
        try:
            from engines.ai.comfy_service import comfy_service
            online = comfy_service.is_connected()
        except Exception:
            online = False
        if online:
            self._sb_ai.setText("[ AI: ONLINE ]")
            self._sb_ai.setStyleSheet(self._active_cell)
        else:
            self._sb_ai.setText("[ AI: OFFLINE ]")
            self._sb_ai.setStyleSheet(self._dim_cell)

    def _connect_status_signals(self):
        events.guardian_status_changed.connect(self._on_guardian_status)
        events.track_changed.connect(self._on_track_changed)

    def _on_guardian_status(self, is_running: bool):
        if is_running:
            self._sb_guardian.setText("[ GUARDIAN: ARMED ]")
            self._sb_guardian.setStyleSheet(self._active_cell)
        else:
            self._sb_guardian.setText("[ GUARDIAN: OFF ]")
            self._sb_guardian.setStyleSheet(self._dim_cell)

    def _on_track_changed(self, track_info: dict):
        title = track_info.get("title", "")
        if title:
            clean_title = title[:24] + ("…" if len(title) > 24 else "")
            self._sb_lyrics.setText(f"[ ♪ {clean_title.upper()} ]")
            self._sb_lyrics.setStyleSheet(self._active_cell)
        else:
            self._sb_lyrics.setText("[ LYRICS: OFF ]")
            self._sb_lyrics.setStyleSheet(self._dim_cell)

    # ── Keyboard shortcuts ─────────────────────────────────────────
    def _init_shortcuts(self):
        views = [
            self.media_view, self.guardian_view,
            self.lyrics_view, self.ai_view, self.settings_view
        ]
        for i, view in enumerate(views, 1):
            sc = QShortcut(QKeySequence(f"Ctrl+{i}"), self)
            sc.activated.connect(lambda v=view: self.switchTo(v))

        # Ctrl+G — toggle Guardian
        sc_g = QShortcut(QKeySequence("Ctrl+G"), self)
        sc_g.activated.connect(self._toggle_guardian)

        # Ctrl+M — toggle Lyrics tracking
        sc_m = QShortcut(QKeySequence("Ctrl+M"), self)
        sc_m.activated.connect(self._toggle_lyrics)

        # Ctrl+D — focus download input
        sc_d = QShortcut(QKeySequence("Ctrl+D"), self)
        sc_d.activated.connect(self._focus_download)

        # Ctrl+L — clear active log
        sc_l = QShortcut(QKeySequence("Ctrl+L"), self)
        sc_l.activated.connect(self._clear_active_log)

    def _toggle_guardian(self):
        from engines.guardian.guardian_service import guardian_service
        if guardian_service.is_running:
            guardian_service.stop()
        else:
            guardian_service.start()

    def _toggle_lyrics(self):
        sw = self.lyrics_view.lyrics_switch
        sw.setChecked(not sw.isChecked())

    def _focus_download(self):
        self.switchTo(self.media_view)
        self.media_view.url_input.setFocus()

    def _clear_active_log(self):
        """Clear the log panel of whichever view is currently visible."""
        for view, attr in [
            (self.media_view,    "log_panel"),
            (self.guardian_view, "log_panel"),
        ]:
            if view.isVisible():
                panel = getattr(view, attr, None)
                if panel:
                    panel.clear()
                    return

    # ── System tray ────────────────────────────────────────────────
    def _init_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        icon = self.windowIcon()
        if icon.isNull():
            icon = QApplication.style().standardIcon(
                QApplication.style().StandardPixmap.SP_ComputerIcon
            )
        self.tray_icon.setIcon(icon)
        self.tray_icon.setToolTip("OmniTool PowerSuite — running in background")

        menu = QMenu()

        show_action = QAction("Open OmniTool Dashboard", self)
        show_action.triggered.connect(self.show_dashboard)
        menu.addAction(show_action)

        panic_action = QAction("Emergency Panic Action…", self)
        panic_action.triggered.connect(self._confirm_panic)
        menu.addAction(panic_action)

        menu.addSeparator()

        quit_action = QAction("Quit OmniTool", self)
        quit_action.triggered.connect(self.quit_application)
        menu.addAction(quit_action)

        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.show_dashboard()

    def _confirm_panic(self):
        """Panic action requires explicit confirmation — it's destructive."""
        reply = QMessageBox.warning(
            self,
            "Emergency Panic Action",
            "This will wipe your clipboard and trigger the panic response.\n\nContinue?",
            QMessageBox.Yes | QMessageBox.Cancel,
            QMessageBox.Cancel
        )
        if reply == QMessageBox.Yes:
            from engines.guardian.guardian_service import guardian_service
            guardian_service.trigger_panic_action()

    def show_dashboard(self):
        self.show()
        self.activateWindow()
        self.raise_()

    def closeEvent(self, event):
        minimize = config.get("app", "minimize_to_tray", True)
        if minimize and self.tray_icon.isVisible():
            self.hide()
            self.tray_icon.showMessage(
                "OmniTool",
                "Running in background. Right-click the tray icon to quit.",
                QSystemTrayIcon.Information,
                2000
            )
            event.ignore()
        else:
            event.accept()

    def quit_application(self):
        try:
            from engines.guardian.guardian_service import guardian_service
            guardian_service.stop()
        except Exception:
            pass
        self.tray_icon.hide()
        QApplication.quit()

