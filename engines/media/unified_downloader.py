import os
import re
import csv
import json
import time
import queue
import threading
import requests
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from core.config import config
from core.event_bus import events

class UnifiedMediaEngine:
    """
    Consolidated download engine for YouTube (videos, playlists) and Spotify
    (tracks, albums, playlists, CSV exports) with background thread pool execution.
    """

    def __init__(self):
        self._executor = None
        self._active_downloads = {}  # track_id -> status dict
        self._lock = threading.Lock()
        self._is_cancelled = False

    def detect_input_type(self, source: str) -> str:
        """Determines the type of input provided by the user."""
        source = source.strip()
        if os.path.isfile(source) and source.lower().endswith(".csv"):
            return "csv"
        if "spotify.com" in source:
            if "/playlist/" in source:
                return "spotify_playlist"
            if "/track/" in source:
                return "spotify_track"
            if "/album/" in source:
                return "spotify_album"
        if ("youtube.com" in source or "youtu.be" in source):
            if "list=" in source:
                return "youtube_playlist"
            return "youtube_video"
        return "query"

    def parse_spotify_csv(self, file_path: str) -> list[str]:
        """Extracts track names and artists from a Spotify CSV export."""
        tracks = []
        with open(file_path, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                title = row.get("Track Name", "").strip()
                artist = row.get("Artist Name(s)", "").strip()
                if title:
                    query = f"{title} {artist}".strip() if artist else title
                    tracks.append(query)
        return tracks

    def get_spotify_tracks(self, url: str) -> list[str]:
        """
        Fetches track queries from Spotify.
        First tries official Spotipy API if credentials exist, then falls back
        to embed page scraping without requiring any auth keys.
        """
        client_id = config.get("spotify", "client_id")
        client_secret = config.get("spotify", "client_secret")

        # Extract ID
        playlist_match = re.search(r"playlist/([a-zA-Z0-9]+)", url)
        track_match = re.search(r"track/([a-zA-Z0-9]+)", url)
        album_match = re.search(r"album/([a-zA-Z0-9]+)", url)

        # 1. Try Spotipy API if configured
        if client_id and client_secret and "PASTE" not in client_id:
            try:
                import spotipy
                from spotipy.oauth2 import SpotifyClientCredentials
                sp = spotipy.Spotify(
                    auth_manager=SpotifyClientCredentials(
                        client_id=client_id,
                        client_secret=client_secret
                    ),
                    requests_timeout=15
                )

                if playlist_match:
                    p_id = playlist_match.group(1)
                    tracks = []
                    results = sp.playlist_items(p_id, additional_types=('track',))
                    while results:
                        for item in results.get("items", []):
                            t = item.get("track")
                            if t and t.get("name"):
                                artists = ", ".join(a["name"] for a in t.get("artists", []))
                                tracks.append(f"{t['name']} {artists}".strip())
                        results = sp.next(results) if results.get("next") else None
                    if tracks:
                        return tracks

                elif album_match:
                    a_id = album_match.group(1)
                    tracks = []
                    results = sp.album_tracks(a_id)
                    while results:
                        for t in results.get("items", []):
                            if t and t.get("name"):
                                artists = ", ".join(a["name"] for a in t.get("artists", []))
                                tracks.append(f"{t['name']} {artists}".strip())
                        results = sp.next(results) if results.get("next") else None
                    if tracks:
                        return tracks

                elif track_match:
                    t_id = track_match.group(1)
                    t = sp.track(t_id)
                    artists = ", ".join(a["name"] for a in t.get("artists", []))
                    return [f"{t['name']} {artists}".strip()]
            except Exception as e:
                print(f"[MediaEngine] Spotipy API failed, falling back to scraper: {e}")

        # 2. Fallback: Embed scraper for playlists
        if playlist_match:
            p_id = playlist_match.group(1)
            embed_url = f"https://open.spotify.com/embed/playlist/{p_id}"
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0"}
            res = requests.get(embed_url, headers=headers, timeout=10)
            if res.status_code == 200:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(res.text, "html.parser")
                script_tag = soup.find("script", id="__NEXT_DATA__")
                if script_tag and script_tag.string:
                    data = json.loads(script_tag.string)
                    raw_tracks = (
                        data.get("props", {})
                        .get("pageProps", {})
                        .get("state", {})
                        .get("data", {})
                        .get("entity", {})
                        .get("trackList", [])
                    )
                    scraped = []
                    for t in raw_tracks:
                        title = t.get("title")
                        subtitle = t.get("subtitle")
                        if title:
                            scraped.append(f"{title} {subtitle}".strip() if subtitle else title)
                    if scraped:
                        return scraped

        raise ValueError(f"Could not extract tracks from Spotify URL: {url}")

    def download_item(self, query_or_url: str, output_folder: str = None, audio_format: str = None):
        """Downloads a single track or video by URL or search query using yt-dlp."""
        if self._is_cancelled:
            return

        out_dir = output_folder or config.get("media", "download_dir") or str(Path.home() / "Downloads" / "OmniTool")
        fmt = audio_format or config.get("media", "audio_format", "mp3")
        os.makedirs(out_dir, exist_ok=True)

        task_id = str(abs(hash(query_or_url)))[:8]
        display_title = query_or_url
        events.download_started.emit(task_id, display_title)

        is_search = not (query_or_url.startswith("http://") or query_or_url.startswith("https://"))
        target = f"ytsearch1:{query_or_url}" if is_search else query_or_url

        def progress_hook(d):
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes") or 0
                pct = (downloaded / total * 100.0) if total > 0 else 0.0
                speed = d.get("_speed_str", "").strip()
                eta = d.get("_eta_str", "").strip()
                status_str = f"{pct:.1f}% ({speed}, ETA {eta})" if speed else f"{pct:.1f}%"
                events.download_progress.emit(task_id, pct, status_str)
            elif d.get("status") == "finished":
                events.download_progress.emit(task_id, 99.0, "Processing audio...")

        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": os.path.join(out_dir, "%(title)s.%(ext)s"),
            "quiet": True,
            "no_warnings": True,
            "progress_hooks": [progress_hook],
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": fmt,
                    "preferredquality": config.get("media", "audio_quality", "192"),
                },
                {"key": "FFmpegMetadata"},
            ],
            "ignoreerrors": True,
        }

        try:
            import yt_dlp
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(target, download=True)
                if info:
                    title = info.get("title") or display_title
                    saved_file = os.path.join(out_dir, f"{title}.{fmt}")
                    events.download_finished.emit(task_id, saved_file)
                else:
                    events.download_failed.emit(task_id, "No match found")
        except Exception as e:
            events.download_failed.emit(task_id, str(e))

    def start_batch_download(self, items: list[str], output_folder: str = None, concurrency: int = None, wait: bool = False):
        """Starts batch downloading in the background (or blocks until done when wait=True)."""
        self._is_cancelled = False
        workers = concurrency or config.get("media", "concurrency", 3)
        self._executor = ThreadPoolExecutor(max_workers=workers)

        def runner():
            futures = []
            for item in items:
                if self._is_cancelled:
                    break
                futures.append(self._executor.submit(self.download_item, item, output_folder))
            for fut in futures:
                try:
                    fut.result()
                except Exception:
                    pass
            self._executor.shutdown(wait=True)

        t = threading.Thread(target=runner, daemon=not wait)
        t.start()
        if wait:
            t.join()
        return t

    def cancel_all(self):
        """Cancels queued downloads."""
        self._is_cancelled = True
        if self._executor:
            self._executor.shutdown(wait=False, cancel_futures=True)

media_engine = UnifiedMediaEngine()
