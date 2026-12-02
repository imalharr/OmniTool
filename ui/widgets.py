"""
ui/widgets.py — Shared Neo-Brutalist custom widgets for OmniTool.

  LogPanel       Industrial diagnostic log with timestamps & tactile controls
  PillBadge      High-voltage sticker badge (sharp geometry, high contrast)
  SectionDivider Heavy industrial divider rule with bracketed tags
  AccentSwatch   Tactile square color tiles for Neo-Brutalist palettes
"""

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QLabel, QPushButton, QFrame
)
from qfluentwidgets import CaptionLabel, BodyLabel


# ─────────────────────────── LogPanel ─────────────────────────────────
class LogPanel(QWidget):
    """
    Industrial diagnostic log widget with timestamps and tactile controls.
    """

    def __init__(self, title: str = "", parent=None):
        super().__init__(parent)
        self._count = 0
        self._init_ui(title)

    def _init_ui(self, title):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        # ── Toolbar ──────────────────────────────────────────────
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        header_title = title if title else "DIAGNOSTIC LOG"
        title_lbl = BodyLabel(f"// {header_title.upper()}")
        title_lbl.setStyleSheet("color: #f4f4f6; font-weight: 900; font-family: Consolas, monospace; letter-spacing: 1px;")
        toolbar.addWidget(title_lbl)

        toolbar.addStretch()

        self._count_lbl = QLabel("[ 00 ENTRIES ]")
        self._count_lbl.setStyleSheet(
            "color: #a1a1aa; background: #141418; border: 1px solid #2e2e38; "
            "padding: 2px 8px; font-family: Consolas, monospace; font-size: 11px; font-weight: bold; border-radius: 2px;"
        )
        toolbar.addWidget(self._count_lbl)

        self._clear_btn = QPushButton("CLEAR")
        self._clear_btn.setFixedHeight(24)
        self._clear_btn.setStyleSheet(
            "QPushButton {"
            "  background: #18181c; color: #a1a1aa; border: 2px solid #2e2e38;"
            "  border-radius: 2px; padding: 0 10px; font-family: Consolas, monospace;"
            "  font-size: 11px; font-weight: 900; letter-spacing: 0.5px;"
            "}"
            "QPushButton:hover { color: #ffffff; border-color: #f4f4f6; background: #222228; }"
            "QPushButton:pressed { background: #09090b; }"
        )
        self._clear_btn.setToolTip("Purge log buffer (Ctrl+L)")
        self._clear_btn.clicked.connect(self.clear)
        toolbar.addWidget(self._clear_btn)

        root.addLayout(toolbar)

        # ── Terminal List ────────────────────────────────────────
        self._list = QListWidget()
        self._list.setStyleSheet(
            "QListWidget {"
            "  background: #09090b;"
            "  color: #f4f4f6;"
            "  border: 2px solid #2e2e38;"
            "  border-radius: 3px;"
            "  padding: 8px;"
            "  font-family: Consolas, monospace;"
            "  font-size: 12px;"
            "}"
            "QListWidget::item {"
            "  padding: 3px 6px;"
            "  border-bottom: 1px solid #141418;"
            "}"
            "QListWidget::item:selected {"
            "  background: #24242c;"
            "  color: #d4ff00;"
            "  border-left: 3px solid #d4ff00;"
            "}"
        )
        root.addWidget(self._list, 1)

    # ── Public API ────────────────────────────────────────────────
    def add(self, text: str, color: str = None):
        """Add a timestamped line. color: 'cyan', 'green', 'red', 'dim', 'warn'."""
        ts   = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}]  {text}"
        item = QListWidgetItem(line)

        col_map = {
            "cyan":  "#00f0ff",
            "green": "#d4ff00",
            "red":   "#ff2a55",
            "dim":   "#71717a",
            "warn":  "#ffaa00",
        }
        hex_col = col_map.get(color, color) if color else None
        if hex_col:
            item.setForeground(QColor(hex_col))

        self._list.addItem(item)
        self._list.scrollToBottom()
        self._count += 1
        cnt_str = f"{self._count:02d}" if self._count < 100 else str(self._count)
        self._count_lbl.setText(f"[ {cnt_str} ENTRIES ]")

    def clear(self):
        self._list.clear()
        self._count = 0
        self._count_lbl.setText("[ 00 ENTRIES ]")


# ─────────────────────────── NeoBadge ─────────────────────────────────
class PillBadge(QLabel):
    """
    Neo-Brutalist sticker status badge.
    High contrast, rectangular geometry, bold uppercase label.
    """

    _STATES = {
        "ok":   ("#000000", "#d4ff00", "#d4ff00"),  # Black on Electric Lime
        "warn": ("#000000", "#ffaa00", "#ffaa00"),  # Black on Safety Amber
        "bad":  ("#ffffff", "#ff2a55", "#ff2a55"),  # White on Crimson
        "off":  ("#71717a", "#18181c", "#2e2e38"),  # Slate on Inset
        "info": ("#000000", "#00f0ff", "#00f0ff"),  # Black on Cyber Cyan
    }

    def __init__(self, text: str = "---", state: str = "off", parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.set(text, state)

    def set(self, text: str, state: str = "off"):
        fg, bg, border = self._STATES.get(state, self._STATES["off"])
        self.setText(text.upper())
        self.setStyleSheet(
            f"QLabel {{"
            f"  color: {fg};"
            f"  background: {bg};"
            f"  border: 2px solid {border};"
            f"  border-radius: 3px;"
            f"  padding: 3px 12px;"
            f"  font-family: Consolas, monospace;"
            f"  font-size: 11px;"
            f"  font-weight: 900;"
            f"  letter-spacing: 0.8px;"
            f"}}"
        )


NeoBadge = PillBadge


# ─────────────────────────── SectionDivider ───────────────────────────
class SectionDivider(QWidget):
    """Heavy industrial section divider with bracketed label."""

    def __init__(self, label: str = "", parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 8, 0, 8)
        row.setSpacing(12)

        left_line = QFrame()
        left_line.setFrameShape(QFrame.HLine)
        left_line.setStyleSheet("border: none; border-top: 2px solid #2e2e38;")
        row.addWidget(left_line, 1)

        if label:
            lbl = QLabel(f"[ {label.upper()} ]")
            lbl.setStyleSheet(
                "color: #a1a1aa; font-family: Consolas, monospace; font-size: 11px; "
                "font-weight: 900; letter-spacing: 1px; background: transparent;"
            )
            row.addWidget(lbl)

            right_line = QFrame()
            right_line.setFrameShape(QFrame.HLine)
            right_line.setStyleSheet("border: none; border-top: 2px solid #2e2e38;")
            row.addWidget(right_line, 1)


# ─────────────────────────── AccentSwatch ─────────────────────────────
class AccentSwatch(QWidget):
    """Square tactile colour blocks for Neo-Brutalist palettes."""
    clicked = Signal(str)

    _PRESETS = [
        ("#d4ff00", "Electric Lime"),
        ("#ffe600", "Cyber Yellow"),
        ("#00f0ff", "Cyber Cyan"),
        ("#ff2a85", "Hot Pink"),
        ("#a78bfa", "Electric Violet"),
        ("#ffffff", "Stark White"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._selected = "#d4ff00"
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)

        self._btns = {}
        for hex_col, name in self._PRESETS:
            btn = QPushButton()
            btn.setFixedSize(32, 32)
            btn.setToolTip(f"{name} [{hex_col}]")
            btn.setStyleSheet(
                f"QPushButton {{ background: {hex_col}; border-radius: 2px;"
                f"  border: 2px solid #000000; }}"
                f"QPushButton:hover {{ border: 2px solid #ffffff; }}"
            )
            btn.clicked.connect(lambda _, c=hex_col: self._pick(c))
            self._btns[hex_col] = btn
            row.addWidget(btn)

        row.addStretch()
        self._mark_selected(self._selected)

    def _pick(self, color: str):
        self._selected = color
        self._mark_selected(color)
        self.clicked.emit(color)

    def _mark_selected(self, color: str):
        for hex_col, btn in self._btns.items():
            if hex_col.lower() == color.lower():
                btn.setStyleSheet(
                    f"QPushButton {{ background: {hex_col}; border-radius: 2px;"
                    f"  border: 3px solid #ffffff; }}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton {{ background: {hex_col}; border-radius: 2px;"
                    f"  border: 2px solid #000000; }}"
                    f"QPushButton:hover {{ border: 2px solid #ffffff; }}"
                )

    def value(self) -> str:
        return self._selected

    def set_value(self, color: str):
        self._selected = color
        self._mark_selected(color)

