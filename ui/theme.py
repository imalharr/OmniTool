"""
OmniTool Neo-Brutalist Stylesheet
Generates a tactile, high-contrast, industrial Neo-Brutalist QSS theme.
No generic blurry gradients or translucent glass soup.
"""

# ── Base Neo-Brutalist Palette ──────────────────────────────────────
_BG        = "#0e0e10"      # Deep raw obsidian canvas
_SURFACE   = "#18181c"      # Solid graphite card container
_INSET     = "#09090b"      # Inset dark panel / input canvas
_BORDER    = "#2e2e38"      # Heavy structural border
_BORDER_HI = "#52525f"      # Elevated structural border
_TEXT      = "#f4f4f6"      # Crisp stark white
_MUTED     = "#a1a1aa"      # Sharp secondary zinc
_DIM       = "#71717a"      # Muted slate


def build_qss(accent: str = "#d4ff00", font_scale: int = 13) -> str:
    """
    Generate Neo-Brutalist QSS string.
    accent: high-energy punch color (defaults to Electric Lime #d4ff00)
    """
    sm = max(9, font_scale - 2)
    lg = font_scale + 5

    return f"""
/* ── Base Canvas ───────────────────────────────────────── */
QWidget {{
    background-color: {_BG};
    color: {_TEXT};
    font-family: Consolas, "JetBrains Mono", "Courier New", monospace;
    font-size: {font_scale}px;
}}

/* ── Tooltips ─────────────────────────────────────────── */
QToolTip {{
    background-color: {_INSET};
    color: {accent};
    border: 2px solid {accent};
    border-radius: 2px;
    padding: 6px 10px;
    font-family: Consolas, monospace;
    font-size: {sm}px;
    font-weight: bold;
}}

/* ── Scrollbars ───────────────────────────────────────── */
QScrollArea, QScrollArea > QWidget > QWidget {{
    background: transparent;
    border: none;
}}
QScrollBar:vertical {{
    background: {_INSET};
    width: 10px;
    border: 1px solid {_BORDER};
    border-radius: 0px;
}}
QScrollBar::handle:vertical {{
    background: {accent};
    border: 1px solid #000000;
    min-height: 28px;
    border-radius: 0px;
}}
QScrollBar::handle:vertical:hover {{
    background: #ffffff;
}}
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {{ height: 0; }}

/* ── Neo-Brutalist Cards ──────────────────────────────── */
CardWidget {{
    background: {_SURFACE};
    border: 2px solid {_BORDER};
    border-radius: 4px;
}}
CardWidget:hover {{
    border: 2px solid {_BORDER_HI};
}}

/* ── Form Inputs & Text Fields ────────────────────────── */
QLineEdit, LineEdit {{
    background: {_INSET};
    color: {_TEXT};
    border: 2px solid {_BORDER};
    border-radius: 3px;
    padding: 6px 12px;
    font-family: Consolas, monospace;
    selection-background-color: {accent};
    selection-color: #000000;
    min-height: 32px;
}}
QLineEdit:focus, LineEdit:focus {{
    border: 2px solid {accent};
    color: #ffffff;
}}
QLineEdit:hover, LineEdit:hover {{
    border: 2px solid {_BORDER_HI};
}}

QTextEdit {{
    background: {_INSET};
    color: {_TEXT};
    border: 2px solid {_BORDER};
    border-radius: 3px;
    padding: 8px 12px;
    font-family: Consolas, monospace;
    selection-background-color: {accent};
    selection-color: #000000;
}}
QTextEdit:focus {{
    border: 2px solid {accent};
}}

QSpinBox, QDoubleSpinBox, SpinBox, DoubleSpinBox {{
    background: {_INSET};
    color: {accent};
    border: 2px solid {_BORDER};
    border-radius: 3px;
    padding: 4px 8px;
    font-family: Consolas, monospace;
    min-height: 30px;
    font-weight: bold;
}}
QSpinBox:focus, QDoubleSpinBox:focus {{
    border: 2px solid {accent};
}}
QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
    background: {_SURFACE};
    border: 1px solid {_BORDER};
    width: 20px;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover,
QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {{
    background: {accent};
}}

QComboBox, ComboBox {{
    background: {_INSET};
    color: {_TEXT};
    border: 2px solid {_BORDER};
    border-radius: 3px;
    padding: 6px 12px;
    font-family: Consolas, monospace;
    min-height: 32px;
    font-weight: bold;
}}
QComboBox:focus {{
    border: 2px solid {accent};
}}
QComboBox QAbstractItemView {{
    background: {_SURFACE};
    color: {_TEXT};
    selection-background-color: {accent};
    selection-color: #000000;
    border: 2px solid {_BORDER_HI};
    border-radius: 2px;
    padding: 4px;
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

/* ── Tactile Neo-Brutalist PushButtons ────────────────── */
QPushButton, PushButton {{
    background: {_SURFACE};
    color: {_TEXT};
    border: 2px solid {_BORDER};
    border-radius: 3px;
    padding: 6px 16px;
    font-family: Consolas, monospace;
    font-weight: bold;
    min-height: 34px;
}}
QPushButton:hover, PushButton:hover {{
    background: #24242c;
    border: 2px solid {accent};
    color: {accent};
}}
QPushButton:pressed, PushButton:pressed {{
    background: {_INSET};
    border: 2px solid {accent};
}}
QPushButton:focus, PushButton:focus {{
    border: 2px solid {accent};
    outline: none;
}}
QPushButton:disabled, PushButton:disabled {{
    color: {_DIM};
    border-color: #1f1f26;
    background: {_INSET};
}}

/* ── Primary Punch Button (Arcade / Synth Style) ─────── */
PrimaryPushButton {{
    background: {accent};
    color: #000000;
    border: 2px solid #000000;
    border-radius: 3px;
    padding: 7px 20px;
    font-weight: 900;
    font-family: Consolas, monospace;
    min-height: 36px;
    letter-spacing: 0.8px;
}}
PrimaryPushButton:hover {{
    background: #ffffff;
    color: #000000;
    border: 2px solid {accent};
}}
PrimaryPushButton:pressed {{
    background: {accent};
    color: #000000;
    border: 2px solid #ffffff;
}}
PrimaryPushButton:focus {{
    border: 2px solid #ffffff;
    outline: none;
}}
PrimaryPushButton:disabled {{
    background: {_BORDER};
    color: {_DIM};
    border-color: #1f1f26;
}}

/* ── Sliders ──────────────────────────────────────────── */
QSlider::groove:horizontal {{
    background: {_INSET};
    height: 8px;
    border: 1px solid {_BORDER};
    border-radius: 0px;
}}
QSlider::handle:horizontal {{
    background: {accent};
    border: 2px solid #000000;
    width: 18px;
    height: 22px;
    margin: -7px 0;
    border-radius: 2px;
}}
QSlider::handle:horizontal:hover {{
    background: #ffffff;
}}
QSlider::sub-page:horizontal {{
    background: {accent};
    border: 1px solid #000000;
}}

/* ── Progress Bar ─────────────────────────────────────── */
QProgressBar {{
    background: {_INSET};
    border: 2px solid {_BORDER};
    border-radius: 2px;
    height: 12px;
    color: transparent;
    text-align: center;
}}
QProgressBar::chunk {{
    background: {accent};
    border-right: 2px solid #000000;
}}

/* ── Terminal Lists & Logs ────────────────────────────── */
QListWidget {{
    background: {_INSET};
    color: {_TEXT};
    border: 2px solid {_BORDER};
    border-radius: 3px;
    padding: 8px;
    font-family: Consolas, monospace;
    font-size: {sm}px;
}}
QListWidget::item {{
    padding: 4px 6px;
    border-bottom: 1px solid #151518;
}}
QListWidget::item:selected {{
    background: #24242c;
    color: {accent};
    border-left: 3px solid {accent};
}}

/* ── SwitchButton ─────────────────────────────────────── */
SwitchButton {{
    background: transparent;
    color: {_TEXT};
    font-family: Consolas, monospace;
    font-weight: bold;
}}

/* ── Menus ────────────────────────────────────────────── */
QMenu {{
    background: {_SURFACE};
    color: {_TEXT};
    border: 2px solid {_BORDER_HI};
    border-radius: 3px;
    padding: 4px;
    font-family: Consolas, monospace;
    font-size: {font_scale}px;
}}
QMenu::item {{
    padding: 6px 16px;
}}
QMenu::item:selected {{
    background: {accent};
    color: #000000;
    font-weight: bold;
}}
QMenu::separator {{
    height: 2px;
    background: {_BORDER};
    margin: 4px 8px;
}}

/* ── Typography / Labels ──────────────────────────────── */
QLabel, TitleLabel, SubtitleLabel, BodyLabel, CaptionLabel {{
    background-color: transparent;
}}

TitleLabel {{
    font-size: {lg}px;
    font-weight: 900;
    color: {accent};
    font-family: Consolas, monospace;
    letter-spacing: 1.5px;
    background-color: transparent;
}}
SubtitleLabel {{
    font-size: {font_scale + 2}px;
    font-weight: 800;
    color: {_TEXT};
    font-family: Consolas, monospace;
    letter-spacing: 0.5px;
    background-color: transparent;
}}
BodyLabel {{
    color: {_TEXT};
    font-family: Consolas, monospace;
    background-color: transparent;
}}
CaptionLabel {{
    color: {_MUTED};
    font-size: {sm}px;
    font-family: Consolas, monospace;
    background-color: transparent;
}}
"""


GLOBAL_QSS = build_qss()

