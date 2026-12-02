from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel
)
from qfluentwidgets import (
    CardWidget, TitleLabel, SubtitleLabel, BodyLabel, CaptionLabel,
    SwitchButton, PushButton, LineEdit, DoubleSpinBox, InfoBar,
    ProgressBar, FluentIcon as FIF
)

from core.config import config
from core.event_bus import events
from engines.lyrics.lyrics_service import lyrics_service
from ui.widgets import PillBadge, SectionDivider


class LyricsView(QWidget):
    """Live Lyrics — Spotify sync, karaoke display, ESP32 streaming."""

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setObjectName("LyricsView")
        self._init_ui()
        self._connect_signals()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 28, 36, 28)
        layout.setSpacing(20)

        title    = TitleLabel("TELEMETRY // LIVE LYRICS & STREAM", self)
        subtitle = CaptionLabel(
            "[ Real-time Spotify audio synchronizer • Hardware ESP32 OLED link • Ctrl+M ]",
            self
        )
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # Now-playing card
        np_card = CardWidget(self)
        np = QVBoxLayout(np_card)
        np.setContentsMargins(22, 20, 22, 20)
        np.setSpacing(10)

        np_header = QHBoxLayout()
        self.track_title_label = SubtitleLabel("NO AUDIO STREAM ACTIVE", np_card)
        self.lyrics_switch = SwitchButton(np_card)
        self.lyrics_switch.setOnText("Tracking")
        self.lyrics_switch.setOffText("Paused")
        self.lyrics_switch.setChecked(False)
        self.lyrics_switch.setToolTip(
            "Start Spotify playback monitoring and lyrics sync  (Ctrl+M)"
        )
        self.lyrics_switch.checkedChanged.connect(self._toggle_lyrics)
        np_header.addWidget(self.track_title_label, 1)
        np_header.addWidget(self.lyrics_switch)
        np.addLayout(np_header)

        meta_row = QHBoxLayout()
        self.artist_label = BodyLabel("ARTIST: --", np_card)
        self.album_label  = CaptionLabel("ALBUM: --", np_card)
        meta_row.addWidget(self.artist_label)
        meta_row.addWidget(self.album_label, 1)
        np.addLayout(meta_row)

        self.track_progress = ProgressBar(np_card)
        self.track_progress.setValue(0)
        self.track_progress.setToolTip("Current track position")
        np.addWidget(self.track_progress)

        layout.addWidget(np_card)

        # Karaoke card
        lyrics_card = CardWidget(self)
        lc = QVBoxLayout(lyrics_card)
        lc.setContentsMargins(28, 28, 28, 28)
        lc.setSpacing(18)

        lc_header = QHBoxLayout()
        lc_header.addWidget(SectionDivider("Synchronized Karaoke Telemetry", lyrics_card))
        layout_copy = PushButton(FIF.COPY, "", lyrics_card)
        layout_copy.setFixedSize(32, 32)
        layout_copy.setToolTip("Copy active lyric string to clipboard")
        layout_copy.setStyleSheet(
            "QPushButton { background: #141418; color: #f4f4f6; border: 2px solid #2e2e38; border-radius: 2px; }"
            "QPushButton:hover { border-color: #d4ff00; background: #222228; }"
        )
        layout_copy.clicked.connect(self._copy_lyric)
        lc_header.addWidget(layout_copy)
        lc.addLayout(lc_header)

        self.current_lyric_label = QLabel("WAITING FOR AUDIO STREAM...", lyrics_card)
        self.current_lyric_label.setWordWrap(True)
        self.current_lyric_label.setStyleSheet(
            "color: #d4ff00; font-size: 30px; font-weight: 900;"
            "font-family: Consolas, monospace; padding: 14px 0; letter-spacing: 1.5px;"
        )
        lc.addWidget(self.current_lyric_label)

        self.next_lyric_label = QLabel("", lyrics_card)
        self.next_lyric_label.setWordWrap(True)
        self.next_lyric_label.setStyleSheet(
            "color: #a1a1aa; font-size: 15px; font-style: italic; font-family: Consolas, monospace; font-weight: bold;"
        )
        lc.addWidget(self.next_lyric_label)

        layout.addWidget(lyrics_card, 1)

        # ESP32 card
        esp_card = CardWidget(self)
        esp = QVBoxLayout(esp_card)
        esp.setContentsMargins(22, 20, 22, 20)
        esp.setSpacing(12)

        esp_header = QHBoxLayout()
        esp_header.addWidget(SubtitleLabel("ESP32 Display Bridge", esp_card))
        self.esp_status = PillBadge("ESP32: ---", "off", esp_card)
        esp_header.addStretch()
        esp_header.addWidget(self.esp_status)
        esp.addLayout(esp_header)

        controls_row = QHBoxLayout()
        controls_row.setSpacing(16)

        ip_col = QVBoxLayout()
        ip_col.addWidget(BodyLabel("ESP32 IP:", esp_card))
        self.ip_input = LineEdit(esp_card)
        self.ip_input.setText(config.get("lyrics", "esp32_ip", ""))
        self.ip_input.setPlaceholderText("192.168.x.x")
        self.ip_input.setToolTip("Local IP address of your ESP32 OLED display")
        self.ip_input.textChanged.connect(lambda v: config.set("lyrics", "esp32_ip", v))
        ip_col.addWidget(self.ip_input)
        controls_row.addLayout(ip_col, 2)

        stream_col = QVBoxLayout()
        stream_col.addWidget(BodyLabel("Stream to ESP32:", esp_card))
        self.stream_switch = SwitchButton(esp_card)
        self.stream_switch.setChecked(config.get("lyrics", "stream_to_esp32", False))
        self.stream_switch.setToolTip(
            "Send current word/line to the ESP32 OLED display over WiFi"
        )
        self.stream_switch.checkedChanged.connect(lambda v: config.set("lyrics", "stream_to_esp32", v))
        stream_col.addWidget(self.stream_switch)
        controls_row.addLayout(stream_col, 1)

        offset_col = QVBoxLayout()
        offset_col.addWidget(BodyLabel("Timing Offset:", esp_card))
        self.offset_spin = DoubleSpinBox(esp_card)
        self.offset_spin.setRange(-2.0, 2.0)
        self.offset_spin.setSingleStep(0.05)
        self.offset_spin.setSuffix(" s")
        self.offset_spin.setValue(config.get("lyrics", "lyric_offset", 0.3))
        self.offset_spin.setToolTip(
            "Shift lyric timing: negative = show earlier, positive = show later"
        )
        self.offset_spin.valueChanged.connect(lambda v: config.set("lyrics", "lyric_offset", v))
        offset_col.addWidget(self.offset_spin)
        controls_row.addLayout(offset_col, 1)

        esp.addLayout(controls_row)
        layout.addWidget(esp_card)

    def _connect_signals(self):
        events.track_changed.connect(self._on_track_changed)
        events.lyric_line_updated.connect(self._on_lyric_updated)

    def _toggle_lyrics(self, checked):
        if checked:
            lyrics_service.start()
            InfoBar.info("Lyrics Sync", "Started Spotify monitoring", parent=self, duration=2000)
        else:
            lyrics_service.stop()
            self.track_title_label.setText("Tracking Paused")

    def _copy_lyric(self):
        import pyperclip
        try:
            pyperclip.copy(self.current_lyric_label.text())
            InfoBar.success("Copied", "Lyric copied to clipboard", parent=self, duration=1500)
        except Exception:
            pass

    def _on_track_changed(self, track_info):
        title  = track_info.get("title", "")
        artist = track_info.get("artist", "")
        album  = track_info.get("album", "")
        self.track_title_label.setText(f"  {title}" if title else "No Track Playing")
        self.artist_label.setText(f"Artist: {artist}")
        self.album_label.setText(f"Album: {album}")
        self.current_lyric_label.setText("Loading lyrics...")
        self.next_lyric_label.setText("")

    def _on_lyric_updated(self, current_text, next_text):
        self.current_lyric_label.setText(current_text)
        self.next_lyric_label.setText(f"  {next_text}" if next_text else "")
