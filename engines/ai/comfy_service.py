import os
import sys
import json
import uuid
import random
import socket
import subprocess
import urllib.request
import urllib.error
from core.config import config


class ComfyService:
    """Interface for managing and dispatching local ComfyUI workflows."""

    def __init__(self):
        self.client_id = str(uuid.uuid4())
        self.server_process = None
        self._last_connected = False
        self._last_check_time = 0.0

    @property
    def server_address(self):
        return config.get("ai", "comfy_server_address", "127.0.0.1:8188")

    def _get_comfy_dir(self) -> str:
        cfg_dir = config.get("ai", "comfy_dir", "")
        if cfg_dir:
            return os.path.expanduser(cfg_dir)
        sibling = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "ComfyUI")
        )
        return sibling if os.path.isdir(sibling) else ""

    def _get_comfy_python(self, comfy_dir: str) -> str:
        cfg_py = config.get("ai", "comfy_python", "")
        if cfg_py:
            return os.path.expanduser(cfg_py)
        if comfy_dir:
            candidates = [
                os.path.join(comfy_dir, "venv", "Scripts", "python.exe"),
                os.path.join(comfy_dir, ".venv", "Scripts", "python.exe"),
                os.path.join(comfy_dir, "venv", "bin", "python"),
                os.path.join(comfy_dir, ".venv", "bin", "python"),
            ]
            for path in candidates:
                if os.path.isfile(path):
                    return path
        return sys.executable

    def is_connected(self) -> bool:
        """
        Ultra-fast connection check.
        Uses raw socket handshake (50ms timeout) to avoid 1.5s HTTP blocking when offline.
        """
        try:
            addr = self.server_address
            if ":" in addr:
                host, port_str = addr.split(":", 1)
                port = int(port_str)
            else:
                host, port = addr, 8188

            # Fast socket handshake: fails in <1ms if offline
            with socket.create_connection((host, port), timeout=0.05):
                pass
        except Exception:
            self._last_connected = False
            return False

        # If port is open, quick verification
        try:
            url = f"http://{self.server_address}/system_stats"
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=0.4) as resp:
                self._last_connected = (resp.status == 200)
                return self._last_connected
        except Exception:
            self._last_connected = False
            return False

    def start_server(self):
        """Starts ComfyUI backend in a background process if not already running."""
        if self.is_connected():
            return True

        comfy_dir = self._get_comfy_dir()
        comfy_python = self._get_comfy_python(comfy_dir)
        if (
            not comfy_dir
            or not os.path.isfile(os.path.join(comfy_dir, "main.py"))
            or not os.path.isfile(comfy_python)
        ):
            return False

        flags = subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0
        self.server_process = subprocess.Popen(
            [comfy_python, "main.py", "--cpu"],
            cwd=comfy_dir,
            creationflags=flags,
        )
        return True

    def stop_server(self):
        """Kills running ComfyUI python instances."""
        if self.server_process and self.server_process.poll() is None:
            try:
                self.server_process.terminate()
            except Exception:
                pass
        if sys.platform == "win32":
            try:
                subprocess.run(
                    'taskkill /F /IM python.exe /FI "WINDOWTITLE eq ComfyUI*"',
                    shell=True,
                    capture_output=True,
                )
            except Exception:
                pass

    def get_checkpoints(self) -> list[str]:
        if not self.is_connected():
            return []
        try:
            url = f"http://{self.server_address}/object_info/CheckpointLoaderSimple"
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=0.8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"][0]
        except Exception:
            return []

    def queue_prompt(
        self,
        pos_prompt: str,
        neg_prompt: str = "",
        steps: int = 15,
        denoise: float = 0.75,
        checkpoint: str = "",
        width: int = 512,
        height: int = 512,
        seed: int = None,
    ) -> dict:
        """
        Builds a standard ComfyUI txt2img workflow graph and dispatches it to /prompt.
        """
        if not self.is_connected():
            raise RuntimeError(f"ComfyUI server is offline at {self.server_address}")

        ckpt = (checkpoint or config.get("ai", "default_checkpoint", "")).strip()
        if not ckpt or ckpt.startswith("No checkpoints"):
            raise ValueError("No valid ComfyUI checkpoint selected.")

        steps = max(1, int(steps))
        denoise = max(0.0, min(1.0, float(denoise)))
        if seed is None:
            seed = random.randint(0, 2**32 - 1)

        workflow = {
            "3": {
                "class_type": "KSampler",
                "inputs": {
                    "seed": int(seed),
                    "steps": steps,
                    "cfg": 7.5,
                    "sampler_name": "euler",
                    "scheduler": "normal",
                    "denoise": denoise,
                    "model": ["4", 0],
                    "positive": ["6", 0],
                    "negative": ["7", 0],
                    "latent_image": ["5", 0],
                },
            },
            "4": {
                "class_type": "CheckpointLoaderSimple",
                "inputs": {
                    "ckpt_name": ckpt,
                },
            },
            "5": {
                "class_type": "EmptyLatentImage",
                "inputs": {
                    "width": int(width),
                    "height": int(height),
                    "batch_size": 1,
                },
            },
            "6": {
                "class_type": "CLIPTextEncode",
                "inputs": {
                    "text": pos_prompt,
                    "clip": ["4", 1],
                },
            },
            "7": {
                "class_type": "CLIPTextEncode",
                "inputs": {
                    "text": neg_prompt,
                    "clip": ["4", 1],
                },
            },
            "8": {
                "class_type": "VAEDecode",
                "inputs": {
                    "samples": ["3", 0],
                    "vae": ["4", 2],
                },
            },
            "9": {
                "class_type": "SaveImage",
                "inputs": {
                    "filename_prefix": "OmniTool",
                    "images": ["8", 0],
                },
            },
        }

        payload = json.dumps({"prompt": workflow, "client_id": self.client_id}).encode("utf-8")
        req = urllib.request.Request(
            f"http://{self.server_address}/prompt",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"ComfyUI rejected prompt ({e.code}): {body}") from e
        except Exception as e:
            raise RuntimeError(f"Failed to queue ComfyUI prompt: {e}") from e


comfy_service = ComfyService()
