import cv2
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QMessageBox, QScrollArea
)
from qfluentwidgets import (
    CardWidget, TitleLabel, SubtitleLabel, BodyLabel, CaptionLabel,
    SwitchButton, PushButton, PrimaryPushButton, SpinBox, InfoBar, FluentIcon as FIF
)

from core.config import config
from core.event_bus import events
from engines.guardian.guardian_service import guardian_service
from ui.widgets import LogPanel, PillBadge, SectionDivider


class GuardianView(QWidget):
    """Guardian Privacy — face ID, absence shield, gesture controls."""

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setObjectName("GuardianView")
        self._init_ui()
        self._connect_signals()

    def _init_ui(self):
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        container = QWidget(scroll)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)

        title    = TitleLabel("GUARDIAN // PERIMETER DEFENSE", container)
        subtitle = CaptionLabel(
            "[ Biometric face recognition • Absence dead-man switch • Gesture telemetry • Ctrl+G ]",
            container
        )
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # ── Compact Master Control Card ───────────────────────────
        master_card = CardWidget(container)
        mc = QVBoxLayout(master_card)
        mc.setContentsMargins(20, 14, 20, 14)
        mc.setSpacing(10)

        # Top row: Engine Title + Switch
        top_row = QHBoxLayout()
        self.daemon_status_title = SubtitleLabel("GUARDIAN ENGINE CORE", master_card)
        top_row.addWidget(self.daemon_status_title, 1)

        self.daemon_switch = SwitchButton(master_card)
        self.daemon_switch.setOnText("Active")
        self.daemon_switch.setOffText("Inactive")
        self.daemon_switch.setChecked(False)
        self.daemon_switch.setToolTip("Start / stop the camera engine  (Ctrl+G)")
        self.daemon_switch.checkedChanged.connect(self._toggle_daemon)
        top_row.addWidget(self.daemon_switch)
        mc.addLayout(top_row)

        # Subsystems inline row
        sub_row = QHBoxLayout()
        sub_row.setSpacing(24)

        g1 = QHBoxLayout()
        g1.setSpacing(8)
        g1.addWidget(BodyLabel("Gestures:", master_card))
        self.gesture_switch = SwitchButton(master_card)
        self.gesture_switch.setChecked(config.get("guardian", "gestures_enabled", True))
        self.gesture_switch.setToolTip("Enable hand-gesture recognition when present")
        self.gesture_switch.checkedChanged.connect(lambda v: config.set("guardian", "gestures_enabled", v))
        g1.addWidget(self.gesture_switch)
        sub_row.addLayout(g1)

        g2 = QHBoxLayout()
        g2.setSpacing(8)
        g2.addWidget(BodyLabel("Absence Shield:", master_card))
        self.shield_switch = SwitchButton(master_card)
        self.shield_switch.setChecked(config.get("guardian", "face_presence_lock", True))
        self.shield_switch.setToolTip("Show privacy overlay when you step away")
        self.shield_switch.checkedChanged.connect(lambda v: config.set("guardian", "face_presence_lock", v))
        g2.addWidget(self.shield_switch)
        sub_row.addLayout(g2)

        g3 = QHBoxLayout()
        g3.setSpacing(8)
        g3.addWidget(BodyLabel("Lock Delay:", master_card))
        self.timeout_spin = SpinBox(master_card)
        self.timeout_spin.setRange(5, 60)
        self.timeout_spin.setValue(int(config.get("guardian", "face_timeout_sec", 10.0)))
        self.timeout_spin.setSuffix(" s")
        self.timeout_spin.setToolTip("Grace period (5-60 s) before the privacy shield appears")
        self.timeout_spin.valueChanged.connect(lambda v: config.set("guardian", "face_timeout_sec", float(v)))
        g3.addWidget(self.timeout_spin)
        sub_row.addLayout(g3)

        g4 = QHBoxLayout()
        g4.setSpacing(8)
        g4.addWidget(BodyLabel("Air Mouse:", master_card))
        self.mouse_switch = SwitchButton(master_card)
        self.mouse_switch.setChecked(config.get("guardian", "air_mouse_enabled", False))
        self.mouse_switch.setToolTip("Control cursor with index finger • Pinch index+thumb to click/drag • Middle+thumb for right click")
        self.mouse_switch.checkedChanged.connect(self._on_air_mouse_toggled)
        g4.addWidget(self.mouse_switch)
        sub_row.addLayout(g4)

        sub_row.addStretch()
        mc.addLayout(sub_row)
        layout.addWidget(master_card)

        # ── Monitor & Actions Card ────────────────────────────────
        monitor_card = CardWidget(container)
        mon = QHBoxLayout(monitor_card)
        mon.setContentsMargins(20, 16, 20, 16)
        mon.setSpacing(20)

        # Left Column: Optical feed + Action buttons (Fixed 360px column)
        left_box = QVBoxLayout()
        left_box.setSpacing(10)

        cam_header = QHBoxLayout()
        cam_header.addWidget(SubtitleLabel("Optical Feed // Cam.0", monitor_card))
        cam_header.addStretch()
        self.enroll_progress = CaptionLabel("", monitor_card)
        self.enroll_progress.setStyleSheet("color: #d4ff00; font-family: Consolas, monospace; font-weight: 900;")
        cam_header.addWidget(self.enroll_progress)
        left_box.addLayout(cam_header)

        self.cam_label = QLabel(monitor_card)
        self.cam_label.setFixedSize(360, 240)
        self.cam_label.setStyleSheet(
            "background: #09090b; border: 2px solid #2e2e38; "
            "border-radius: 3px; color: #71717a; font-family: Consolas, monospace; font-weight: bold;"
        )
        self.cam_label.setAlignment(Qt.AlignCenter)
        self.cam_label.setText("[ CAMERA OFFLINE ]")
        left_box.addWidget(self.cam_label)

        # Action 1: Enroll Face ID (spans full 360px width)
        self.btn_enroll = PrimaryPushButton(FIF.CAMERA, "ENROLL FACE ID", monitor_card)
        self.btn_enroll.setFixedHeight(36)
        self.btn_enroll.setToolTip("Capture 20 face samples to register your Face ID.\nGuardian must be active first.")
        self.btn_enroll.clicked.connect(self._enroll_face_id)
        left_box.addWidget(self.btn_enroll)

        # Action 2 & 3: Lock Now + Panic Wipe (50/50 split)
        actions_row = QHBoxLayout()
        actions_row.setSpacing(10)

        self.btn_shield_now = PushButton(FIF.HIDE, "SHIELD NOW", monitor_card)
        self.btn_shield_now.setFixedHeight(34)
        self.btn_shield_now.setToolTip("Immediately activate the biometric Privacy Shield overlay (Face ID or ESC to dismiss)")
        self.btn_shield_now.clicked.connect(guardian_service.activate_privacy_shield)
        self.btn_lock_now = self.btn_shield_now  # Backward-compatible alias

        self.btn_panic = PushButton(FIF.CANCEL, "PANIC WIPE", monitor_card)
        self.btn_panic.setFixedHeight(34)
        self.btn_panic.setToolTip("Emergency wipe clipboard + switch to decoy content. Requires confirmation.")
        self.btn_panic.setStyleSheet(
            "QPushButton { color: #ffffff; background: #ff2a55; border: 2px solid #000000; font-weight: 900; }"
            "QPushButton:hover { background: #ffffff; color: #ff2a55; border-color: #ff2a55; }"
        )
        self.btn_panic.clicked.connect(self._confirm_panic)

        actions_row.addWidget(self.btn_shield_now, 1)
        actions_row.addWidget(self.btn_panic, 1)
        left_box.addLayout(actions_row)

        mon.addLayout(left_box)

        # Right Column: Status Badges + Diagnostics Log
        right_box = QVBoxLayout()
        right_box.setSpacing(10)
        right_box.addWidget(SubtitleLabel("Status & Telemetry", monitor_card))

        badges_row = QHBoxLayout()
        badges_row.setSpacing(10)
        has_id = guardian_service.has_face_id
        air_active = config.get("guardian", "air_mouse_enabled", False)
        self.face_id_badge   = PillBadge("FACE ID: ON" if has_id else "FACE ID: NONE", "ok" if has_id else "warn", monitor_card)
        self.presence_badge  = PillBadge("PRESENCE: ---", "off", monitor_card)
        self.gesture_badge   = PillBadge("GESTURE: NONE", "info", monitor_card)
        self.air_mouse_badge = PillBadge("MOUSE: AIR ACTIVE" if air_active else "MOUSE: OFF", "ok" if air_active else "off", monitor_card)
        badges_row.addWidget(self.face_id_badge)
        badges_row.addWidget(self.presence_badge)
        badges_row.addWidget(self.gesture_badge)
        badges_row.addWidget(self.air_mouse_badge)
        badges_row.addStretch()
        right_box.addLayout(badges_row)

        self.log_panel = LogPanel("Event Log", monitor_card)
        right_box.addWidget(self.log_panel, 1)

        mon.addLayout(right_box, 1)
        layout.addWidget(monitor_card, 1)

        scroll.setWidget(container)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

    def _connect_signals(self):
        events.guardian_status_changed.connect(self._on_daemon_status)
        events.gesture_detected.connect(self._on_gesture)
        events.security_alert.connect(self._on_alert)
        events.camera_frame_ready.connect(self._on_frame)

    def _on_air_mouse_toggled(self, checked):
        config.set("guardian", "air_mouse_enabled", checked)
        if checked:
            self.air_mouse_badge.set("MOUSE: AIR ACTIVE", "ok")
        else:
            self.air_mouse_badge.set("MOUSE: OFF", "off")

    def _toggle_daemon(self, checked):
        if checked:
            guardian_service.start()
        else:
            guardian_service.stop()

    def _enroll_face_id(self):
        if not guardian_service.is_running:
            InfoBar.warning("Start Guardian First", "Toggle Guardian Active before enrolling Face ID.", parent=self)
            return
        guardian_service.start_enrollment()
        self.enroll_progress.setText("Capturing 0/20...")
        InfoBar.info("Enrolling Face ID", "Look into the camera.", parent=self, duration=4000)
        self._enroll_count = 0
        self._enroll_timer = QTimer(self)
        self._enroll_timer.timeout.connect(self._tick_enroll)
        self._enroll_timer.start(350)

    def _tick_enroll(self):
        self._enroll_count = min(self._enroll_count + 1, 20)
        self.enroll_progress.setText(f"Capturing {self._enroll_count}/20...")
        if self._enroll_count >= 20:
            self._enroll_timer.stop()
            self.enroll_progress.setText("")

    def _confirm_panic(self):
        from PySide6.QtWidgets import QMessageBox
        reply = QMessageBox.warning(
            self, "Panic Wipe",
            "This will wipe your clipboard and trigger the panic response.\n\nContinue?",
            QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel
        )
        if reply == QMessageBox.Yes:
            guardian_service.trigger_panic_action()

    def _on_daemon_status(self, is_running):
        self.daemon_switch.blockSignals(True)
        self.daemon_switch.setChecked(is_running)
        self.daemon_switch.blockSignals(False)
        if not is_running:
            self.cam_label.setText("[ CAMERA OFFLINE ]")
            self.presence_badge.set("PRESENCE: OFFLINE", "off")

    def _on_gesture(self, name):
        self.gesture_badge.set(f"GESTURE: {name.upper()}", "info")
        self.log_panel.add(f"gesture  {name}", color="cyan")

    def _on_alert(self, title, desc):
        if title == "Mode Switched":
            is_air = config.get("guardian", "air_mouse_enabled", False)
            self.mouse_switch.blockSignals(True)
            self.mouse_switch.setChecked(is_air)
            self.mouse_switch.blockSignals(False)
            self._on_air_mouse_toggled(is_air)
            self.log_panel.add(f"{title}: {desc}", color="cyan")
            InfoBar.success(title, desc, parent=self, duration=2500)
            return

        if "Verified" in title or "Return" in title or "Enrolled" in title:
            self.presence_badge.set("PRESENCE: YOU", "ok")
            self.log_panel.add(f"{title}: {desc}", color="green")
            if "Enrolled" in title:
                self.face_id_badge.set("FACE ID: ON", "ok")
                self.enroll_progress.setText("")
        elif "Away" in title or "Absent" in title:
            self.presence_badge.set("PRESENCE: AWAY", "bad")
            self.log_panel.add(f"{title}: {desc}", color="warn")
        elif "Unauthorized" in title:
            self.presence_badge.set("PRESENCE: UNKNOWN", "warn")
            self.log_panel.add(f"{title}: {desc}", color="warn")
        else:
            self.log_panel.add(f"{title}: {desc}")
        InfoBar.info(title, desc, parent=self, duration=2500)

    def _on_frame(self, preview_rgb):
        # Zero CPU cost when viewing other tabs
        if not self.isVisible():
            return
        try:
            h, w, ch = preview_rgb.shape
            qt_img = QImage(preview_rgb.data, w, h, ch * w, QImage.Format_RGB888)
            self.cam_label.setPixmap(QPixmap.fromImage(qt_img))
        except Exception:
            pass
