import os
import subprocess
import threading
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFileDialog
)
from qfluentwidgets import (
    CardWidget, TitleLabel, SubtitleLabel, BodyLabel, CaptionLabel,
    LineEdit, PushButton, PrimaryPushButton, ComboBox, SpinBox,
    ProgressBar, InfoBar, InfoBarPosition, FluentIcon as FIF
)

from core.config import config
from core.event_bus import events
from engines.media.unified_downloader import media_engine
from ui.widgets import LogPanel, SectionDivider


class MediaView(QWidget):
    """Downloader view — YouTube, Spotify, and CSV batch downloads."""

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setObjectName("MediaView")
        self._active_downloads = 0
        self._init_ui()
        self._connect_signals()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 28, 36, 28)
        layout.setSpacing(20)

        # ── Header ────────────────────────────────────────────────
        title    = TitleLabel("MEDIA INGESTION // DOWNLOADER", self)
        subtitle = CaptionLabel(
            "[ YouTube stream capture • Spotify metadata fetch • CSV batch processing • Ctrl+D ]", self
        )
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # ── Input card ────────────────────────────────────────────
        input_card = CardWidget(self)
        in_layout  = QVBoxLayout(input_card)
        in_layout.setContentsMargins(22, 20, 22, 20)
        in_layout.setSpacing(14)

        in_layout.addWidget(SubtitleLabel("Input Target", input_card))

        url_row = QHBoxLayout()
        self.url_input = LineEdit(input_card)
        self.url_input.setPlaceholderText(
            "Paste YouTube / Spotify URL or search string..."
        )
        self.url_input.setClearButtonEnabled(True)
        self.url_input.setToolTip(
            "Paste a YouTube video/playlist URL, Spotify track/album/playlist URL, "
            "or type a search query.  Also accepts a .csv file path."
        )

        self.btn_browse_csv = PushButton(FIF.FOLDER, "Import CSV", input_card)
        self.btn_browse_csv.setToolTip("Load a CSV file of Spotify tracks to batch-download")
        self.btn_browse_csv.clicked.connect(self._browse_csv)

        self.btn_download = PrimaryPushButton(FIF.DOWNLOAD, "EXECUTE DOWNLOAD", input_card)
        self.btn_download.setToolTip("Start download  (Enter)")
        self.btn_download.clicked.connect(self._start_download)

        url_row.addWidget(self.url_input, 1)
        url_row.addWidget(self.btn_browse_csv)
        url_row.addWidget(self.btn_download)
        in_layout.addLayout(url_row)

        # ── Settings sub-row ─────────────────────────────────────
        in_layout.addWidget(SectionDivider("Output Parameters", input_card))
        opts_row = QHBoxLayout()
        opts_row.setSpacing(14)

        opts_row.addWidget(BodyLabel("Format:", input_card))
        self.format_combo = ComboBox(input_card)
        self.format_combo.addItems(["mp3", "wav", "m4a", "flac"])
        self.format_combo.setCurrentText(config.get("media", "audio_format", "mp3"))
        self.format_combo.setToolTip("Audio output format")
        self.format_combo.currentTextChanged.connect(
            lambda v: config.set("media", "audio_format", v)
        )
        opts_row.addWidget(self.format_combo)

        opts_row.addWidget(BodyLabel("Threads:", input_card))
        self.workers_spin = SpinBox(input_card)
        self.workers_spin.setRange(1, 8)
        self.workers_spin.setValue(config.get("media", "concurrency", 3))
        self.workers_spin.setToolTip(
            "Concurrent download threads for batch jobs (1 = sequential, 4 = recommended)"
        )
        self.workers_spin.valueChanged.connect(
            lambda v: config.set("media", "concurrency", v)
        )
        opts_row.addWidget(self.workers_spin)
        opts_row.addStretch()

        self.btn_dest = PushButton(FIF.SETTING, "Target Path", input_card)
        self.btn_dest.setToolTip("Change the destination folder for downloads")
        self.btn_dest.clicked.connect(self._change_destination)

        self.btn_open_folder = PushButton(FIF.FOLDER, "Open Folder", input_card)
        self.btn_open_folder.setToolTip("Open the download folder in Explorer")
        self.btn_open_folder.clicked.connect(self._open_destination)

        opts_row.addWidget(self.btn_dest)
        opts_row.addWidget(self.btn_open_folder)
        in_layout.addLayout(opts_row)

        # Destination path label (separate row so it never gets compressed)
        dest_dir = config.get("media", "download_dir") or str(Path.home() / "Downloads" / "OmniTool")
        self.dest_label = BodyLabel(
            f"DESTINATION: {dest_dir}", input_card
        )
        self.dest_label.setStyleSheet("color: #a1a1aa; font-family: Consolas, monospace; font-size: 11px; background: #0c0c0e; padding: 4px 8px; border: 1px solid #27272a; border-radius: 2px;")
        in_layout.addWidget(self.dest_label)

        layout.addWidget(input_card)

        # ── Status card ───────────────────────────────────────────
        status_card = CardWidget(self)
        st_layout   = QVBoxLayout(status_card)
        st_layout.setContentsMargins(22, 20, 22, 20)
        st_layout.setSpacing(10)

        # Progress row
        prog_row = QHBoxLayout()
        self.current_item_label = BodyLabel("Idle — ready for input", status_card)
        self.speed_label = CaptionLabel("", status_card)
        prog_row.addWidget(self.current_item_label, 1)
        prog_row.addWidget(self.speed_label)

        self.btn_cancel = PushButton(FIF.CANCEL, "Cancel", status_card)
        self.btn_cancel.setToolTip("Cancel the current download batch")
        self.btn_cancel.setVisible(False)
        self.btn_cancel.clicked.connect(self._cancel_download)
        prog_row.addWidget(self.btn_cancel)

        self.progress_bar = ProgressBar(status_card)
        self.progress_bar.setValue(0)

        st_layout.addLayout(prog_row)
        st_layout.addWidget(self.progress_bar)

        # LogPanel replaces raw QListWidget
        self.log_panel = LogPanel("Activity Log", status_card)
        st_layout.addWidget(self.log_panel, 1)

        layout.addWidget(status_card, 1)

    def _connect_signals(self):
        events.download_started.connect(self._on_download_started)
        events.download_progress.connect(self._on_download_progress)
        events.download_finished.connect(self._on_download_finished)
        events.download_failed.connect(self._on_download_failed)

    # ── Handlers ──────────────────────────────────────────────────
    def _browse_csv(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Spotify CSV", "", "CSV Files (*.csv)"
        )
        if path:
            self.url_input.setText(path)

    def _change_destination(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Download Directory")
        if folder:
            config.set("media", "download_dir", folder)
            self.dest_label.setText(f"→  {folder}")

    def _open_destination(self):
        dest = config.get("media", "download_dir") or str(Path.home() / "Downloads" / "OmniTool")
        os.makedirs(dest, exist_ok=True)
        subprocess.Popen(f'explorer "{os.path.abspath(dest)}"')

    def _cancel_download(self):
        # Signal engine to abort (best-effort)
        try:
            media_engine.cancel_all()
        except Exception:
            pass
        self._active_downloads = 0
        self.btn_cancel.setVisible(False)
        self.current_item_label.setText("Cancelled")
        self.log_panel.add("Download batch cancelled", color="warn")

    def _start_download(self):
        target = self.url_input.text().strip()
        if not target:
            InfoBar.warning(
                "Empty Input", "Enter a URL or select a CSV file.",
                parent=self, position=InfoBarPosition.TOP
            )
            return

        input_type = media_engine.detect_input_type(target)
        self.log_panel.add(f"Detected: {input_type}", color="dim")
        self.btn_cancel.setVisible(True)

        if input_type == "csv":
            try:
                tracks = media_engine.parse_spotify_csv(target)
                self.log_panel.add(f"Batch loaded: {len(tracks)} tracks", color="cyan")
                media_engine.start_batch_download(tracks)
            except Exception as e:
                self.btn_cancel.setVisible(False)
                InfoBar.error("CSV Error", str(e), parent=self)

        elif "spotify" in input_type:
            self.log_panel.add("Resolving Spotify track listing in background…", color="cyan")
            self.current_item_label.setText("Fetching Spotify metadata…")
            self.btn_download.setEnabled(False)

            def _resolve_and_start():
                try:
                    tracks = media_engine.get_spotify_tracks(target)
                    def _on_resolved():
                        self.btn_download.setEnabled(True)
                        if tracks:
                            self.log_panel.add(f"Resolved {len(tracks)} tracks — dispatching to engine…", color="green")
                            media_engine.start_batch_download(tracks)
                        else:
                            self.log_panel.add("No playable tracks found in Spotify target", color="warn")
                            self.current_item_label.setText("Idle")
                            self.btn_cancel.setVisible(False)
                    QTimer.singleShot(0, _on_resolved)
                except Exception as e:
                    def _on_error():
                        self.btn_download.setEnabled(True)
                        self.btn_cancel.setVisible(False)
                        self.current_item_label.setText("Error")
                        InfoBar.error("Spotify Error", str(e), parent=self)
                    QTimer.singleShot(0, _on_error)

            threading.Thread(target=_resolve_and_start, daemon=True).start()

        else:
            media_engine.start_batch_download([target])

    def _on_download_started(self, task_id, title):
        self._active_downloads += 1
        self.current_item_label.setText(f"Downloading: {title}")
        self.progress_bar.setValue(0)
        self.log_panel.add(f"→ {title}", color="cyan")

    def _on_download_progress(self, task_id, pct, status_str):
        self.progress_bar.setValue(int(pct))
        # Extract speed if present in status_str
        if "KiB/s" in status_str or "MiB/s" in status_str:
            parts = status_str.split()
            for i, p in enumerate(parts):
                if "iB/s" in p:
                    self.speed_label.setText(f"{parts[i-1] if i > 0 else ''} {p}")
                    break
        else:
            self.current_item_label.setText(status_str[:60])

    def _on_download_finished(self, task_id, saved_path):
        self._active_downloads = max(0, self._active_downloads - 1)
        self.progress_bar.setValue(100)
        filename = os.path.basename(saved_path)
        self.log_panel.add(f"✓ {filename}", color="green")
        if self._active_downloads == 0:
            self.btn_cancel.setVisible(False)
            self.current_item_label.setText("Idle — ready for input")
            self.speed_label.setText("")
        InfoBar.success("Complete", filename, parent=self, duration=3000)

    def _on_download_failed(self, task_id, error_msg):
        self._active_downloads = max(0, self._active_downloads - 1)
        self.log_panel.add(f"✗ {error_msg}", color="red")
        if self._active_downloads == 0:
            self.btn_cancel.setVisible(False)
        InfoBar.error("Failed", error_msg, parent=self, duration=4000)


