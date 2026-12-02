from PySide6.QtCore import QObject, Signal

class EventBus(QObject):
    """
    Central Qt-based event bus for thread-safe signaling between background
    worker engines (Media, Guardian, Lyrics) and the Fluent UI.
    """
    # Media Downloader Signals
    download_started = Signal(str, str)     # track_id/url, title
    download_progress = Signal(str, float, str)  # track_id, percentage (0-100), status text
    download_finished = Signal(str, str)    # track_id, saved_path
    download_failed = Signal(str, str)      # track_id, error_message

    # Guardian Security Signals
    guardian_status_changed = Signal(bool)  # is_running
    gesture_detected = Signal(str)          # gesture_name (e.g., "Open Hand", "OK Gesture")
    security_alert = Signal(str, str)       # alert_type, description
    camera_frame_ready = Signal(object)     # QImage or numpy frame for live preview

    # Lyrics & Music HUD Signals
    track_changed = Signal(dict)            # {"title": ..., "artist": ..., "album": ..., "cover_url": ...}
    lyric_line_updated = Signal(str, str)   # current_line, next_line
    word_updated = Signal(str, float)       # active_word, progress
    esp32_status_changed = Signal(bool, str)# connected, status_msg

    # Global Notification
    toast_requested = Signal(str, str, str) # title, message, type ("info", "success", "warning", "error")

# Global singleton event bus
events = EventBus()
