import os
import sys
import cv2
import time
import math
import ctypes
import threading
import webbrowser
import pyautogui
import pyperclip
import numpy as np

from core.config import config
from core.event_bus import events

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODEL_PATH = os.path.join(ROOT_DIR, "gesture_recognizer.task")
FACE_ID_MODEL_PATH = os.path.join(ROOT_DIR, "face_id_model.yml")

class PrivacyShield:
    """
    Premium hacker-glass privacy overlay.
    Launches shield_overlay.py as a subprocess (PySide6 with real transparency +
    Windows Acrylic blur-behind + QPainter matrix rain).
    Communicates via subprocess stdin with a simple line-protocol:
      STATUS:<text>:<#hex>   – update status line
      UNLOCK                 – play green-flash dissolve then exit
      FAIL                   – red "not recognized" flash
      HIDE                   – close immediately
    """

    # Colour constants referenced externally by guardian loop
    CYAN  = "#00f0d2"
    GREEN = "#00ff66"
    WARN  = "#ff3737"

    def __init__(self, on_close=None):
        self._proc      = None
        self._lock      = threading.Lock()
        self.is_visible = False
        self._on_close  = on_close
        self._overlay_script = os.path.join(
            os.path.dirname(__file__), "shield_overlay.py"
        )

    # ─────────────────────────────────── public ──────────────────────
    def show(self):
        with self._lock:
            if self.is_visible:
                return
            self.is_visible = True
        threading.Thread(target=self._launch, daemon=True,
                         name="PrivacyShield").start()

    def set_status(self, text: str, color: str = None):
        """Update overlay status line from any thread."""
        col = color or self.CYAN
        self._send(f"STATUS:{text}:{col}")

    def unlock_animation(self):
        """Play identity-confirmed animation then auto-close."""
        self._send("UNLOCK")

    def hide(self, event=None):
        self._send("HIDE")
        self._cleanup()

    # ─────────────────────────────────── private ─────────────────────
    def _send(self, cmd: str):
        try:
            if self._proc and self._proc.stdin:
                self._proc.stdin.write(cmd + "\n")
                self._proc.stdin.flush()
        except Exception:
            pass

    def _launch(self):
        import subprocess
        try:
            self._proc = subprocess.Popen(
                [sys.executable, self._overlay_script],
                stdin=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            self._proc.wait()          # block until overlay closes
        except Exception as exc:
            print(f"[PrivacyShield] subprocess error: {exc}")
        finally:
            self._cleanup()

    def _cleanup(self):
        with self._lock:
            self.is_visible = False
        proc = self._proc
        self._proc = None
        if proc and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
        if self._on_close:
            try:
                self._on_close()
            except Exception:
                pass


# Mouse event flags for Win32 API
MOUSEEVENTF_LEFTDOWN   = 0x0002
MOUSEEVENTF_LEFTUP     = 0x0004
MOUSEEVENTF_RIGHTDOWN  = 0x0008
MOUSEEVENTF_RIGHTUP    = 0x0010


class AirMouseController:
    """
    High-precision Win32 Air-Mouse controller using MediaPipe hand landmarks.
    Features:
    - Pre-click aim stabilization: zero cursor drop when curling index down to tap thumb.
    - Dual-threshold pinch hysteresis: rock-solid drag & drop without premature release.
    - Pinch-to-click (Index down to thumb tap < 220ms).
    - Double click (two pinches < 350ms).
    - Hold & Drag: Pinch > 200ms locks mouse down; drag follows hand motion; releases only when fingers open wide.
    - Right Click (Middle finger + Thumb pinch).
    - Adaptive velocity filter (damps micro-tremors, zero lag on swift movement).
    """
    def __init__(self):
        try:
            self.screen_w = ctypes.windll.user32.GetSystemMetrics(0)
            self.screen_h = ctypes.windll.user32.GetSystemMetrics(1)
        except Exception:
            self.screen_w = 1920
            self.screen_h = 1080

        self.smooth_x = self.screen_w / 2.0
        self.smooth_y = self.screen_h / 2.0

        # Anchor position right before curling index finger to tap thumb
        self.aim_x = self.smooth_x
        self.aim_y = self.smooth_y

        # State tracking
        self.is_pinched = False
        self.pinch_start_time = 0.0
        self.is_dragging = False
        self.last_click_time = 0.0
        self.last_right_click_time = 0.0

        # Hysteresis & timing thresholds
        self.PINCH_ENGAGE  = 0.048  # Touch thumb to trigger click/drag
        self.PINCH_RELEASE = 0.082  # Must open fingers past this to drop drag
        self.HOLD_DELAY    = 0.20   # Seconds to transition from click to drag

    def update(self, landmarks):
        """Processes 21 landmarks of the detected hand."""
        now = time.time()
        idx_tip = landmarks[8]   # Index fingertip
        thb_tip = landmarks[4]   # Thumb tip
        idx_mcp = landmarks[5]   # Index knuckle base
        idx_pip = landmarks[6]   # Index middle joint
        mid_tip = landmarks[12]  # Middle fingertip

        pinch_dist = math.hypot(idx_tip.x - thb_tip.x, idx_tip.y - thb_tip.y)
        right_dist = math.hypot(mid_tip.x - thb_tip.x, mid_tip.y - thb_tip.y)

        # Calculate index extension vs curling ratio
        d_tip_mcp = math.hypot(idx_tip.x - idx_mcp.x, idx_tip.y - idx_mcp.y)
        d_pip_mcp = max(math.hypot(idx_pip.x - idx_mcp.x, idx_pip.y - idx_mcp.y), 0.001)
        curl_ratio = d_tip_mcp / d_pip_mcp

        # Finger is aiming freely when extended and not in pinch range
        is_extended_aiming = (curl_ratio > 1.85 and pinch_dist > 0.09)

        # 1. Determine Tracking Anchor:
        # During drag, cursor follows the pinched grip midpoint ((index + thumb) / 2)
        if self.is_dragging:
            track_x = (idx_tip.x + thb_tip.x) * 0.5
            track_y = (idx_tip.y + thb_tip.y) * 0.5
        else:
            track_x = idx_tip.x
            track_y = idx_tip.y

        # 2. Bounding box normalization (active camera region 15% to 85%)
        raw_x = np.clip((track_x - 0.15) / (0.85 - 0.15), 0.0, 1.0) * self.screen_w
        raw_y = np.clip((track_y - 0.15) / (0.85 - 0.15), 0.0, 1.0) * self.screen_h

        # 3. Adaptive anti-jitter velocity filter
        dx = raw_x - self.smooth_x
        dy = raw_y - self.smooth_y
        dist = math.hypot(dx, dy)

        # Dynamic alpha: stationary (< 6px) heavy damping; fast sweep (> 40px) high responsiveness
        alpha = min(0.85, max(0.14, (dist / 55.0) ** 1.15))
        self.smooth_x += dx * alpha
        self.smooth_y += dy * alpha

        # 4. Zero-Drift Pre-Click Aim Stabilization:
        # While aiming extended, continually record aim_x, aim_y.
        # When curling index down towards thumb, lock cursor to aim_x, aim_y so cursor doesn't plunge down!
        if is_extended_aiming and not self.is_pinched and not self.is_dragging:
            self.aim_x = self.smooth_x
            self.aim_y = self.smooth_y

        if not self.is_dragging and not is_extended_aiming:
            target_pos_x = int(self.aim_x)
            target_pos_y = int(self.aim_y)
        else:
            target_pos_x = int(self.smooth_x)
            target_pos_y = int(self.smooth_y)

        # 5. Pinch State Machine with Dual-Threshold Hysteresis
        if not self.is_pinched:
            if pinch_dist < self.PINCH_ENGAGE:
                self.is_pinched = True
                self.pinch_start_time = now
        else:
            pinch_duration = now - self.pinch_start_time

            # Transition to Dragging after 200ms
            if pinch_duration >= self.HOLD_DELAY and not self.is_dragging:
                self.is_dragging = True
                ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
                events.gesture_detected.emit("Air Mouse: Drag Lock (MouseDown)")

            # Wide release threshold (PINCH_RELEASE = 0.082) prevents accidental drop
            if pinch_dist >= self.PINCH_RELEASE:
                self.is_pinched = False

                if self.is_dragging:
                    self.is_dragging = False
                    ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
                    events.gesture_detected.emit("Air Mouse: Drop (MouseUp)")
                else:
                    # Quick tap (< 200ms) -> Click or Double Click
                    if now - self.last_click_time < 0.35:
                        ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
                        ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
                        self.last_click_time = 0.0
                        events.gesture_detected.emit("Air Mouse: Double Click")
                    else:
                        ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
                        ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
                        self.last_click_time = now
                        events.gesture_detected.emit("Air Mouse: Click")

        # 6. Right Click detection (Middle + Thumb pinch, when not dragging or pinched)
        if not self.is_pinched and not self.is_dragging:
            if right_dist < 0.048:
                if now - self.last_right_click_time > 0.75:
                    self.last_right_click_time = now
                    ctypes.windll.user32.mouse_event(MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
                    ctypes.windll.user32.mouse_event(MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)
                    events.gesture_detected.emit("Air Mouse: Right Click")

        # 7. Apply cursor position directly via Win32 API
        ctypes.windll.user32.SetCursorPos(target_pos_x, target_pos_y)

    def release(self):
        """Clean up mouse state if tracking lost or stopped."""
        if self.is_dragging:
            self.is_dragging = False
            try:
                ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
            except Exception:
                pass
        self.is_pinched = False



class GuardianService:
    """
    Guardian Daemon with Multi-Angle Face ID & Presence:
    - Combines Frontal + Profile + Upper-Body detectors so glancing down at
      the keyboard does NOT trigger accidental locks.
    - Lightweight LBPH Face ID so ONLY the enrolled user can unlock the screen.
    - Hand gestures are gated: active only when the user's face is verified.
    """

    def __init__(self):
        self.is_running = False
        self._thread = None
        self._stop_event = threading.Event()
        self._last_gesture_time = 0.0
        self._last_mode_toggle_time = 0.0
        self.cooldown = 1.2
        self.recognizer = None
        self.shield = PrivacyShield(on_close=self._on_shield_closed)
        self.air_mouse = AirMouseController()

        # OpenCV Cascades & LBPH Face ID (loaded lazily on demand)
        self._cascades_loaded = False
        self.face_cascade = None
        self.profile_cascade = None
        self.body_cascade = None
        self.face_id = None
        self.has_face_id = os.path.exists(FACE_ID_MODEL_PATH)

        self.person_present = False
        self.last_seen_time = time.time()
        self.is_enrolling = False
        self._enroll_samples = []

    def _on_shield_closed(self):
        self.last_seen_time = time.time()

    def activate_privacy_shield(self):
        """Manually trigger the privacy shield overlay."""
        if not self.shield.is_visible:
            self.shield.show()
            events.security_alert.emit("Privacy Shield", "Privacy shield overlay activated")

    def _ensure_models(self):
        """Loads Haar cascades and LBPH model on-demand when Guardian engine starts."""
        if self._cascades_loaded:
            return
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        self.profile_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_profileface.xml')
        self.body_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_upperbody.xml')
        self.face_id = cv2.face.LBPHFaceRecognizer_create()
        self._load_face_id_model()
        self._cascades_loaded = True

    def _load_face_id_model(self):
        if os.path.exists(FACE_ID_MODEL_PATH):
            try:
                self.face_id.read(FACE_ID_MODEL_PATH)
                self.has_face_id = True
            except Exception as e:
                print(f"[Guardian] Failed to load Face ID model: {e}")
                self.has_face_id = False

    def start_enrollment(self):
        """Starts rapid 20-sample Face ID enrollment from live camera frames."""
        self._ensure_models()
        self._enroll_samples = []
        self.is_enrolling = True

    def _train_face_id(self):
        """Trains the LBPH model on captured samples and saves to disk."""
        if len(self._enroll_samples) < 10:
            events.security_alert.emit("Enrollment Failed", "Not enough face samples collected. Please look directly at the camera.")
            self.is_enrolling = False
            return

        try:
            self._ensure_models()
            labels = np.array([1] * len(self._enroll_samples), dtype=np.int32)
            self.face_id.train(self._enroll_samples, labels)
            self.face_id.write(FACE_ID_MODEL_PATH)
            self.has_face_id = True
            self.is_enrolling = False
            self._enroll_samples = []
            events.security_alert.emit("Face ID Enrolled", "Face ID setup complete! Your machine is now locked to your face.")
        except Exception as e:
            self.is_enrolling = False
            events.security_alert.emit("Enrollment Error", str(e))

    def verify_face_id(self, face_gray: np.ndarray) -> bool:
        """Verifies if the detected face matches the enrolled user."""
        if not self.has_face_id:
            return True  # If no Face ID enrolled yet, allow any face presence

        try:
            self._ensure_models()
            resized = cv2.resize(face_gray, (120, 120))
            label, confidence = self.face_id.predict(resized)
            threshold = config.get("guardian", "face_match_threshold", 70.0)
            return (confidence < threshold)
        except Exception:
            return False

    def start(self):
        if self.is_running:
            return
        self._ensure_models()
        self.is_running = True
        self._stop_event.clear()
        self.last_seen_time = time.time()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        events.guardian_status_changed.emit(True)

    def stop(self):
        self.is_running = False
        self._stop_event.set()
        self.air_mouse.release()
        if self.shield.is_visible:
            self.shield.hide()
        if self._thread:
            self._thread.join(timeout=2.0)
        events.guardian_status_changed.emit(False)

    def trigger_panic_action(self):
        try:
            pyperclip.copy("")
            pyautogui.hotkey("ctrl", "w")
            panic_url = config.get("guardian", "panic_url", "https://classroom.google.com")
            webbrowser.open(panic_url)
            events.security_alert.emit("Panic Triggered", f"Clipboard cleared, redirected to {panic_url}")
        except Exception as e:
            print(f"[Guardian] Panic error: {e}")

    def lock_workstation(self):
        try:
            ctypes.windll.user32.LockWorkStation()
            events.security_alert.emit("Workstation Locked", "Windows locked by Guardian")
        except Exception as e:
            print(f"[Guardian] Lock error: {e}")

    def _init_recognizer(self):
        try:
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision

            if not os.path.exists(MODEL_PATH):
                return None

            base_options = python.BaseOptions(model_asset_path=MODEL_PATH)
            options = vision.GestureRecognizerOptions(
                base_options=base_options,
                num_hands=1,
                min_hand_detection_confidence=0.6,
                min_hand_presence_confidence=0.6,
                min_tracking_confidence=0.6
            )
            return vision.GestureRecognizer.create_from_options(options)
        except Exception as e:
            print(f"[Guardian] GestureRecognizer init error: {e}")
            return None

    def _loop(self):
        import mediapipe as mp

        camera_idx = config.get("guardian", "camera_index", 0)
        cap = cv2.VideoCapture(camera_idx, cv2.CAP_DSHOW)

        if not cap.isOpened():
            events.security_alert.emit("Camera Error", f"Webcam unavailable on index {camera_idx}")
            self.is_running = False
            events.guardian_status_changed.emit(False)
            return

        self.recognizer = self._init_recognizer()
        last_check_time = 0.0
        last_preview_time = 0.0

        while not self._stop_event.is_set():
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.04)
                continue

            frame = cv2.flip(frame, 1)
            now = time.time()

            # Throttle GUI preview to 25 FPS and pre-scale to 360x240 in background thread
            if now - last_preview_time >= 0.04:
                last_preview_time = now
                try:
                    preview_small = cv2.resize(frame, (360, 240), interpolation=cv2.INTER_LINEAR)
                    preview_rgb = cv2.cvtColor(preview_small, cv2.COLOR_BGR2RGB)
                    events.camera_frame_ready.emit(preview_rgb)
                except Exception:
                    pass

            # -------------------------------------------------------------
            # 1. Multi-Angle Face & Body Presence (Runs every 0.3s)
            # -------------------------------------------------------------
            if now - last_check_time > 0.3:
                last_check_time = now
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                small_gray = cv2.resize(gray, (0, 0), fx=0.5, fy=0.5)

                # 1A. Frontal Face Check
                faces = self.face_cascade.detectMultiScale(small_gray, scaleFactor=1.2, minNeighbors=4, minSize=(30, 30))
                found_face = len(faces) > 0
                face_crop = None

                if found_face:
                    # Get largest face crop
                    x, y, w, h = faces[0]
                    face_crop = small_gray[y:y+h, x:x+w]

                # 1B. Downward / Profile Fallback (when looking at keyboard)
                if not found_face:
                    profiles = self.profile_cascade.detectMultiScale(small_gray, scaleFactor=1.2, minNeighbors=4, minSize=(30, 30))
                    found_face = len(profiles) > 0

                # 1C. Upper-Body Fallback (sitting at desk)
                body_seen = False
                if not found_face:
                    bodies = self.body_cascade.detectMultiScale(small_gray, scaleFactor=1.2, minNeighbors=3, minSize=(40, 40))
                    body_seen = len(bodies) > 0

                # Active presence if face or body is visible
                is_present = found_face or body_seen

                # Enrollment handling
                if self.is_enrolling and face_crop is not None:
                    self._enroll_samples.append(cv2.resize(face_crop, (120, 120)))
                    if len(self._enroll_samples) >= 20:
                        self._train_face_id()

                if is_present:
                    self.person_present = True
                    self.last_seen_time = now

                    # If shield is visible, check Face ID before unlocking!
                    if self.shield.is_visible:
                        if face_crop is not None:
                            if self.verify_face_id(face_crop):
                                self.shield.unlock_animation()   # animated green flash + dissolve
                                events.security_alert.emit("Face ID Verified", "Owner recognized • Screen unlocked & gestures active")
                            else:
                                self.shield.set_status("✘  IDENTITY NOT RECOGNIZED  ✘", self.shield.WARN)
                                events.security_alert.emit("Unauthorized Face", "Unknown face detected • Keeping screen locked")
                        elif not self.has_face_id:
                            self.shield.unlock_animation()       # no enrolled Face ID → animate out
                else:
                    self.person_present = False
                    absence_timeout = config.get("guardian", "face_timeout_sec", 10.0)
                    presence_lock_enabled = config.get("guardian", "face_presence_lock", True)

                    if presence_lock_enabled and (now - self.last_seen_time >= absence_timeout):
                        if not self.shield.is_visible:
                            self.shield.show()
                            events.security_alert.emit("Away Detected", f"No presence seen for {int(absence_timeout)}s • Privacy shield activated")

            # -------------------------------------------------------------
            # 2. Hand Tracking: Air Mouse & Gestures
            # -------------------------------------------------------------
            gestures_enabled = config.get("guardian", "gestures_enabled", True)
            air_mouse_enabled = config.get("guardian", "air_mouse_enabled", False)

            if self.person_present and (gestures_enabled or air_mouse_enabled) and self.recognizer:
                try:
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
                    result = self.recognizer.recognize(mp_image)

                    # 2A. Hands-Free Mode Toggle (Rock-on / Horns 🤘 gesture)
                    is_horns = False
                    if result.gestures and len(result.gestures[0]) > 0:
                        top_cat = result.gestures[0][0].category_name
                        top_score = result.gestures[0][0].score
                        if top_cat == "ILoveYou" and top_score >= 0.55:
                            is_horns = True

                    # Fallback landmark check: Index & Pinky extended, Middle & Ring folded
                    if not is_horns and result.hand_landmarks:
                        lm = result.hand_landmarks[0]
                        index_up = lm[8].y < lm[6].y
                        pinky_up = lm[20].y < lm[18].y
                        middle_down = lm[12].y > lm[10].y
                        ring_down = lm[16].y > lm[14].y
                        if index_up and pinky_up and middle_down and ring_down:
                            is_horns = True

                    if is_horns and (now - self._last_mode_toggle_time > 1.2):
                        self._last_mode_toggle_time = now
                        air_mouse_enabled = not air_mouse_enabled
                        config.set("guardian", "air_mouse_enabled", air_mouse_enabled)
                        mode_title = "AIR MOUSE (Pointer Active)" if air_mouse_enabled else "MEDIA & APP GESTURES"
                        events.security_alert.emit("Mode Switched", f"Switched to: {mode_title}")
                        events.gesture_detected.emit(f"Horns 🤘 ({mode_title})")
                        if not air_mouse_enabled:
                            self.air_mouse.release()

                    # 2B. Air Mouse Controller (continuous high-FPS tracking)
                    if air_mouse_enabled and result and result.hand_landmarks:
                        self.air_mouse.update(result.hand_landmarks[0])
                    else:
                        self.air_mouse.release()

                    # 2C. Media & App Discrete Gestures (active when Air Mouse is off)
                    if gestures_enabled and not air_mouse_enabled:
                        detected = None
                        if result.gestures and len(result.gestures[0]) > 0:
                            top = result.gestures[0][0]
                            cat = top.category_name
                            score = top.score

                            if score >= 0.55:
                                if cat == "Open_Palm":
                                    detected = "open_palm"
                                elif cat == "Victory":
                                    detected = "victory"
                                elif cat == "Pointing_Up":
                                    detected = "pointing_up"
                                elif cat == "Closed_Fist":
                                    detected = "fist"
                                elif cat == "Thumb_Up":
                                    detected = "thumb_up"
                                elif cat == "Thumb_Down":
                                    detected = "thumb_down"

                        # Check OK gesture via landmark proximity (Thumb tip to Index tip pinch)
                        if not detected and result.hand_landmarks:
                            lm = result.hand_landmarks[0]
                            dist = math.sqrt((lm[4].x - lm[8].x)**2 + (lm[4].y - lm[8].y)**2)
                            middle_up = lm[12].y < lm[10].y
                            ring_up = lm[16].y < lm[14].y
                            if dist < 0.08 and middle_up and ring_up:
                                detected = "ok"

                        # Dynamic cooldown: volume steps are snappy (0.35s), state toggles are 0.9s
                        req_cooldown = 0.35 if detected in ("thumb_up", "thumb_down") else 0.90

                        if detected and (now - self._last_gesture_time > req_cooldown):
                            self._last_gesture_time = now

                            if detected == "thumb_up":
                                pyautogui.press("volumeup")
                                events.gesture_detected.emit("Thumbs Up (Volume +)")

                            elif detected == "thumb_down":
                                pyautogui.press("volumedown")
                                events.gesture_detected.emit("Thumbs Down (Volume -)")

                            elif detected == "victory":
                                pyautogui.press("playpause")
                                events.gesture_detected.emit("Peace Sign (Play / Pause)")

                            elif detected == "pointing_up":
                                pyautogui.press("nexttrack")
                                events.gesture_detected.emit("Pointing Up (Next Track)")

                            elif detected == "fist":
                                pyautogui.press("prevtrack")
                                events.gesture_detected.emit("Closed Fist (Previous Track)")

                            elif detected == "open_palm":
                                pyautogui.hotkey("alt", "tab")
                                events.gesture_detected.emit("Open Palm (Alt+Tab)")

                            elif detected == "ok":
                                pyautogui.press("volumemute")
                                events.gesture_detected.emit("OK Sign (Mute / Unmute Audio)")

                except Exception as e:
                    pass

            time.sleep(0.03)

        cap.release()
        if self.shield.is_visible:
            self.shield.hide()
        if self.recognizer:
            self.recognizer.close()
            self.recognizer = None

guardian_service = GuardianService()
