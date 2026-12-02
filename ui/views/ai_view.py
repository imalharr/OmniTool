import webbrowser
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit
)
from qfluentwidgets import (
    CardWidget, TitleLabel, SubtitleLabel, BodyLabel, CaptionLabel,
    ComboBox, Slider, PushButton, PrimaryPushButton, InfoBar, FluentIcon as FIF
)

from core.config import config
from engines.ai.comfy_service import comfy_service
from ui.widgets import PillBadge, SectionDivider


class AiView(QWidget):
    """AI Creative Studio — local ComfyUI image generation."""

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setObjectName("AiView")
        self._init_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._check_comfy_status)
        self.timer.start(5000)
        self._check_comfy_status()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 28, 36, 28)
        layout.setSpacing(20)

        title    = TitleLabel("AI GENERATIVE LAB // COMFYUI", self)
        subtitle = CaptionLabel("[ Local latent diffusion pipeline • Neural inpainting engine • Prompt matrix ]", self)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # Server management card
        server_card = CardWidget(self)
        s = QVBoxLayout(server_card)
        s.setContentsMargins(22, 20, 22, 20)
        s.setSpacing(12)

        s_header = QHBoxLayout()
        self.status_title = SubtitleLabel("COMFYUI BACKEND NODE", server_card)
        self.server_pill  = PillBadge("OFFLINE", "bad", server_card)

        self.btn_start = PrimaryPushButton(FIF.POWER_BUTTON, "START SERVER", server_card)
        self.btn_start.setToolTip(
            "Start the ComfyUI backend process.\n"
            "Requires ComfyUI directory set in Settings > Paths."
        )
        self.btn_start.clicked.connect(self._start_comfy_server)

        self.btn_refresh = PushButton(FIF.SYNC, "Refresh", server_card)
        self.btn_refresh.setToolTip("Check ComfyUI connection status")
        self.btn_refresh.clicked.connect(self._check_comfy_status)

        self.btn_open_web = PushButton(FIF.SHARE, "Open Web UI", server_card)
        self.btn_open_web.setToolTip("Open ComfyUI web interface in your browser")
        self.btn_open_web.clicked.connect(self._open_web_ui)

        s_header.addWidget(self.status_title, 1)
        s_header.addWidget(self.server_pill)
        s_header.addWidget(self.btn_start)
        s_header.addWidget(self.btn_refresh)
        s_header.addWidget(self.btn_open_web)
        s.addLayout(s_header)

        ckpt_row = QHBoxLayout()
        ckpt_row.addWidget(BodyLabel("Checkpoint:", server_card))
        self.ckpt_combo = ComboBox(server_card)
        self.ckpt_combo.setPlaceholderText("Select model checkpoint...")
        self.ckpt_combo.setToolTip(
            "Checkpoint models are loaded from ComfyUI/models/checkpoints/"
        )
        self.ckpt_combo.currentTextChanged.connect(
            lambda txt: config.set("ai", "default_checkpoint", txt)
            if txt and not txt.startswith("No checkpoints") else None
        )
        ckpt_row.addWidget(self.ckpt_combo, 1)
        s.addLayout(ckpt_row)

        layout.addWidget(server_card)

        # Prompt card
        prompt_card = CardWidget(self)
        p = QVBoxLayout(prompt_card)
        p.setContentsMargins(22, 20, 22, 20)
        p.setSpacing(12)

        p.addWidget(SubtitleLabel("Prompt Configuration", prompt_card))

        p.addWidget(BodyLabel("Positive Prompt:", prompt_card))
        self.pos_prompt = QTextEdit(prompt_card)
        self.pos_prompt.setPlainText(
            config.get("ai", "pos_prompt", "high quality photo, detailed, masterpiece, 8k")
        )
        self.pos_prompt.setFixedHeight(72)
        self.pos_prompt.setToolTip("Describe what you want to generate")
        p.addWidget(self.pos_prompt)

        p.addWidget(BodyLabel("Negative Prompt:", prompt_card))
        self.neg_prompt = QTextEdit(prompt_card)
        self.neg_prompt.setPlainText(
            config.get("ai", "neg_prompt", "blurry, distorted, low quality, artifacts, watermark")
        )
        self.neg_prompt.setFixedHeight(60)
        self.neg_prompt.setToolTip("Describe what to avoid in the output")
        p.addWidget(self.neg_prompt)

        p.addWidget(SectionDivider("Parameters", prompt_card))

        sliders_row = QHBoxLayout()
        sliders_row.setSpacing(20)

        denoise_val = config.get("ai", "denoise_strength", None)
        if denoise_val is not None:
            denoise_slider_val = max(10, min(100, int(round(float(denoise_val) * 100))))
        else:
            denoise_slider_val = max(10, min(100, int(config.get("ai", "denoise", 75))))

        denoise_box = QVBoxLayout()
        self.denoise_label = BodyLabel(f"Denoise: {denoise_slider_val/100:.2f}", prompt_card)
        self.denoise_slider = Slider(Qt.Horizontal, prompt_card)
        self.denoise_slider.setRange(10, 100)
        self.denoise_slider.setValue(denoise_slider_val)
        self.denoise_slider.setToolTip("Denoising strength — lower = closer to input image")
        self.denoise_slider.valueChanged.connect(
            lambda v: (
                self.denoise_label.setText(f"Denoise: {v/100:.2f}"),
                config.set("ai", "denoise_strength", round(v / 100.0, 2))
            )
        )
        denoise_box.addWidget(self.denoise_label)
        denoise_box.addWidget(self.denoise_slider)
        sliders_row.addLayout(denoise_box)

        steps_val = config.get("ai", "inference_steps", None)
        if steps_val is None:
            steps_val = config.get("ai", "steps", 15)
        steps_slider_val = max(5, min(50, int(steps_val)))

        steps_box = QVBoxLayout()
        self.steps_label = BodyLabel(f"Steps: {steps_slider_val}", prompt_card)
        self.steps_slider = Slider(Qt.Horizontal, prompt_card)
        self.steps_slider.setRange(5, 50)
        self.steps_slider.setValue(steps_slider_val)
        self.steps_slider.setToolTip("Inference steps — more = better quality but slower")
        self.steps_slider.valueChanged.connect(
            lambda v: (
                self.steps_label.setText(f"Steps: {v}"),
                config.set("ai", "inference_steps", v)
            )
        )
        steps_box.addWidget(self.steps_label)
        steps_box.addWidget(self.steps_slider)
        sliders_row.addLayout(steps_box)

        p.addLayout(sliders_row)

        generate_row = QHBoxLayout()
        generate_row.addStretch()
        self.btn_generate = PrimaryPushButton(FIF.PALETTE, "DISPATCH GENERATION", prompt_card)
        self.btn_generate.setToolTip(
            "Dispatch the prompt matrix to ComfyUI.\n"
            "ComfyUI backend must be active."
        )
        self.btn_generate.setEnabled(False)
        self.btn_generate.clicked.connect(self._generate)
        generate_row.addWidget(self.btn_generate)
        p.addLayout(generate_row)

        layout.addWidget(prompt_card, 1)

    def _start_comfy_server(self):
        if comfy_service.start_server():
            InfoBar.info("ComfyUI Starting", "Launching backend... connecting in a few seconds.", parent=self, duration=4000)
        else:
            InfoBar.error("Launch Error", "Could not find ComfyUI directory or venv python.", parent=self, duration=4000)

    def _check_comfy_status(self):
        online = comfy_service.is_connected()
        addr = comfy_service.server_address
        if online:
            self.server_pill.set("ONLINE", "ok")
            self.status_title.setText(f"ComfyUI Server  [ {addr} ]")
            self.btn_start.setEnabled(False)
            self.btn_generate.setEnabled(True)
            checkpoints = comfy_service.get_checkpoints()
            prev = self.ckpt_combo.currentText()
            if not prev or prev.startswith("No checkpoints"):
                prev = config.get("ai", "default_checkpoint", "")
            self.ckpt_combo.blockSignals(True)
            self.ckpt_combo.clear()
            if checkpoints:
                self.ckpt_combo.addItems(checkpoints)
                if prev in checkpoints:
                    self.ckpt_combo.setCurrentText(prev)
            else:
                self.ckpt_combo.addItem("No checkpoints in models/checkpoints/")
            self.ckpt_combo.blockSignals(False)
        else:
            self.server_pill.set("OFFLINE", "bad")
            self.status_title.setText(f"ComfyUI Server  [ {addr} ]")
            self.btn_start.setEnabled(True)
            self.btn_generate.setEnabled(False)

    def _generate(self):
        pos = self.pos_prompt.toPlainText().strip()
        neg = self.neg_prompt.toPlainText().strip()
        config.set("ai", "pos_prompt", pos)
        config.set("ai", "neg_prompt", neg)
        try:
            comfy_service.queue_prompt(
                pos, neg,
                steps=self.steps_slider.value(),
                denoise=self.denoise_slider.value() / 100.0,
                checkpoint=self.ckpt_combo.currentText()
            )
            InfoBar.success("Queued", "Generation job sent to ComfyUI.", parent=self, duration=3000)
        except Exception as e:
            InfoBar.error("Generation Error", str(e), parent=self, duration=4000)

    def _open_web_ui(self):
        webbrowser.open(f"http://{comfy_service.server_address}")
