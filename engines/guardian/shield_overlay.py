"""
shield_overlay.py  -  Standalone PySide6 Guardian Privacy Shield
Run as subprocess; receives commands on stdin, renders a premium
hacker-glass overlay with real transparency + Acrylic blur.

STDIN PROTOCOL:
  STATUS:<text>:<#hexcolor>  - update status line
  UNLOCK                     - play identity-confirmed animation then exit
  FAIL                       - flash red "not recognized" status
  HIDE                       - close immediately
"""

import sys
import os
import random
import math
import threading

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import (
    Qt, QTimer, QRect, QObject, Signal, QPropertyAnimation,
    QEasingCurve
)
from PySide6.QtGui import (
    QPainter, QColor, QFont, QFontMetrics,
    QLinearGradient, QPen, QBrush, QPixmap,
    QKeyEvent
)

# ──────────────────────────── Palette ─────────────────────────────────
BG    = QColor(4,   8,  14, 248)
CYAN  = QColor(0,  240, 210)
GREEN = QColor(0,  255, 102)
RED   = QColor(255, 55,  55)

CHARS = list(
    "アイウエオカキクケコサシスセソタチツテト"
    "ナニヌネノ01ABCDEF#$%&<>/\\|!?"
)

# ──────────────────────────── Matrix column ───────────────────────────
class Col:
    def __init__(self, x, h, cw, ch):
        self.x  = x
        self.sh = h
        self.cw = cw
        self.ch = ch
        self.reset()

    def reset(self):
        self.y     = random.randint(-24, -1)
        self.trail = []
        self.max_t = random.randint(9, 22)
        self.speed = random.choice([1, 1, 1, 2])

    def step(self):
        self.trail.append(random.choice(CHARS))
        if len(self.trail) > self.max_t:
            self.trail.pop(0)
        self.y += self.speed
        if self.y * self.ch > self.sh + self.max_t * self.ch:
            if random.random() > 0.65:
                self.reset()

# ──────────────────────────── Stdin bridge ────────────────────────────
class StdinBridge(QObject):
    cmd = Signal(str)

# ──────────────────────────── Main overlay ────────────────────────────
class Shield(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)

        geo = QApplication.primaryScreen().geometry()
        self.setGeometry(geo)
        self._W = geo.width()
        self._H = geo.height()

        # Runtime state
        self._status_txt = "SCANNING BIOMETRICS..."
        self._status_col = CYAN
        self._tick       = 0
        self._ul_step    = 0
        self._phase      = "idle"
        self._flash_a    = 0     # green flash alpha during unlock

        # Matrix columns
        cw, ch = 18, 18
        n = self._W // cw + 3
        self._cols = [Col(i * cw, self._H, cw, ch) for i in range(n)]
        self._cw   = cw
        self._ch   = ch

        # Pre-bake fonts
        self._f_matrix = QFont("Consolas", 11, QFont.Weight.Bold)
        self._f_icon   = QFont("Consolas", 50, QFont.Weight.Bold)
        self._f_title  = QFont("Consolas", 13, QFont.Weight.Bold)
        self._f_status = QFont("Consolas", 14, QFont.Weight.Bold)
        self._f_hint   = QFont("Consolas",  9)

        # Pre-bake scanline overlay pixmap for 60 FPS rendering
        self._scanline_pixmap = QPixmap(self._W, self._H)
        self._scanline_pixmap.fill(Qt.GlobalColor.transparent)
        sp = QPainter(self._scanline_pixmap)
        sp.setPen(QPen(QColor(0, 0, 0, 42), 1))
        for sy in range(0, self._H, 4):
            sp.drawLine(0, sy, self._W, sy)
        sp.end()

        # Render timer  ~25 fps
        self._rtimer = QTimer(self)
        self._rtimer.timeout.connect(self._frame)
        self._rtimer.start(40)

        # Unlock stepper
        self._utimer = QTimer(self)
        self._utimer.timeout.connect(self._unlock_step)

        # Stdin listener on a daemon thread
        self._bridge = StdinBridge()
        self._bridge.cmd.connect(self._on_cmd)
        self._reader_thread = threading.Thread(target=self._stdin_worker, daemon=True)
        self._reader_thread.start()

        # Fade-in
        self.setWindowOpacity(0.0)
        self._anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._anim.setDuration(450)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.setFocus()
        self._anim.start()

    def _stdin_worker(self):
        try:
            for line in sys.stdin:
                line = line.strip()
                if line:
                    self._bridge.cmd.emit(line)
        except Exception:
            pass

    # ── Stdin command ────────────────────────────────────────────────
    def _on_cmd(self, cmd: str):
        if cmd.startswith("STATUS:"):
            rest  = cmd[7:]
            parts = rest.split(":", 1)
            self._status_txt = parts[0]
            self._status_col = QColor(parts[1]) if len(parts) > 1 else CYAN
        elif cmd == "UNLOCK":
            self._status_txt = "\u2726  IDENTITY CONFIRMED  \u2726"
            self._status_col = GREEN
            self._phase  = "unlock"
            self._ul_step = 0
            self._utimer.start(52)
        elif cmd == "FAIL":
            self._status_txt = "\u2718  IDENTITY NOT RECOGNIZED  \u2718"
            self._status_col = RED
        elif cmd == "HIDE":
            self._do_close()

    # ── Frame tick ───────────────────────────────────────────────────
    def _frame(self):
        for c in self._cols:
            c.step()
        self._tick += 1
        self.update()

    # ── Unlock animation ─────────────────────────────────────────────
    def _unlock_step(self):
        self._ul_step += 1
        if self._ul_step <= 8:
            self._flash_a = 150 if self._ul_step % 2 == 0 else 0
        elif self._ul_step <= 38:
            self._flash_a = 0
            frac = (self._ul_step - 8) / 30
            self.setWindowOpacity(max(0.0, 1.0 - frac))
        else:
            self._utimer.stop()
            self._do_close()

    def _do_close(self):
        self._rtimer.stop()
        self._utimer.stop()
        self.close()
        QApplication.quit()

    # ── Paint ────────────────────────────────────────────────────────
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        W, H = self._W, self._H

        # Background
        p.fillRect(0, 0, W, H, BG)

        # Green flash during unlock
        if self._flash_a > 0:
            p.fillRect(0, 0, W, H, QColor(0, 255, 102, self._flash_a))

        # ── Matrix rain ───────────────────────────────────────────
        p.setFont(self._f_matrix)
        for col in self._cols:
            trail = col.trail
            tlen  = len(trail)
            if tlen == 0:
                continue
            for t, ch in enumerate(trail):
                cy = (col.y - tlen + t + 1) * self._ch
                if cy < -self._ch or cy > H:
                    continue
                frac = t / max(tlen - 1, 1)
                if t == tlen - 1:
                    p.setPen(QColor(210, 255, 245, 255))   # head = near-white
                else:
                    val  = max(0, int(175 * (frac ** 1.4)))
                    alph = max(0, int(205 * (frac ** 1.2)))
                    p.setPen(QColor(0, val, max(0, val - 32), alph))
                p.drawText(col.x + 3, cy + self._ch, ch)

        # ── CRT scanlines (Pre-rendered 60 FPS pixmap) ─────────
        p.drawPixmap(0, 0, self._scanline_pixmap)

        # ── Glass panel ───────────────────────────────────────────
        self._draw_panel(p, W, H)

    def _draw_panel(self, p: QPainter, W: int, H: int):
        pw, ph = 430, 215
        cx, cy = W // 2, H // 2

        # Multi-layer glow halos
        for alpha, expand, radius in [
            (7,  32, 18), (13, 24, 15), (22, 16, 13),
            (40,  9, 11), (65,  4,  9),
        ]:
            p.setPen(QPen(QColor(0, 230, 200, alpha), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(
                cx - pw - expand, cy - ph - expand,
                (pw + expand) * 2, (ph + expand) * 2,
                radius, radius,
            )

        # Glass fill
        g = QLinearGradient(cx, cy - ph, cx, cy + ph)
        g.setColorAt(0.00, QColor(18, 42, 64, 218))
        g.setColorAt(0.40, QColor(10, 26, 44, 228))
        g.setColorAt(1.00, QColor( 6, 16, 30, 218))
        p.setBrush(QBrush(g))
        p.setPen(QPen(QColor(0, 205, 180, 165), 2))
        p.drawRoundedRect(cx - pw, cy - ph, pw * 2, ph * 2, 12, 12)

        # Top-edge sheen
        sh = QLinearGradient(cx, cy - ph, cx, cy - ph + 52)
        sh.setColorAt(0.0, QColor(255, 255, 255, 22))
        sh.setColorAt(1.0, QColor(255, 255, 255,  0))
        p.setBrush(QBrush(sh))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(cx - pw + 3, cy - ph + 3, pw * 2 - 6, 50, 10, 10)

        # Inner inset border
        p.setPen(QPen(QColor(0, 110, 95, 65), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(cx - pw + 6, cy - ph + 6, pw * 2 - 12, ph * 2 - 12, 9, 9)

        # Hex icon
        p.setFont(self._f_icon)
        p.setPen(QColor(0, 240, 210, 205))
        p.drawText(QRect(cx - pw, cy - ph, pw * 2, 90),
                   Qt.AlignmentFlag.AlignCenter, "\u2b21")

        # Title
        p.setFont(self._f_title)
        p.setPen(QColor(0, 210, 185, 200))
        p.drawText(QRect(cx - pw, cy - ph + 90, pw * 2, 30),
                   Qt.AlignmentFlag.AlignCenter,
                   "[ GUARDIAN PRIVACY SHIELD ]")

        # Divider
        p.setPen(QPen(QColor(0, 80, 70, 100), 1))
        p.drawLine(cx - pw + 50, cy - ph + 124,
                   cx + pw - 50, cy - ph + 124)

        # Status text
        p.setFont(self._f_status)
        p.setPen(self._status_col)
        p.drawText(QRect(cx - pw, cy - ph + 136, pw * 2, 40),
                   Qt.AlignmentFlag.AlignCenter, self._status_txt)

        # Pulsing dot
        pulse = int(90 + 100 * math.sin(self._tick * 0.18))
        p.setBrush(QBrush(QColor(0, 240, 210, pulse)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(cx - 5, cy + ph - 46, 10, 10)

        # Hint
        p.setFont(self._f_hint)
        p.setPen(QColor(0, 100, 88, 125))
        p.drawText(QRect(cx - pw, cy + ph - 38, pw * 2, 22),
                   Qt.AlignmentFlag.AlignCenter,
                   "Look into webcam to verify Face ID   \u2022   ESC to bypass")

    # ── Focus & ESC bypass ───────────────────────────────────────────
    def mousePressEvent(self, event):
        self.setFocus()
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Backtab):
            self._do_close()


# ──────────────────────────── Entry ───────────────────────────────────
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)
    Shield()
    sys.exit(app.exec())
