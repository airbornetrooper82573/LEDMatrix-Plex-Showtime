"""Showtime v2: reuse the v1.9.1 renderer with read-only providers."""
import io
import random
import time
from urllib.error import HTTPError
from urllib.parse import quote
from PIL import Image
from manager_v18 import PlexShowtimePlugin as Legacy
from manager_v2 import PlexItem
from showtime_providers import Provider, valid_url

class ShowtimePlugin(Legacy):
    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self.media_provider = config.get("media_provider", "plex")
        self.provider = None
        if self.media_provider in ("tofa", "silo"):
            self.provider = Provider(self.media_provider, str(config.get(self.media_provider + "_url", "")), str(config.get(self.media_provider + "_api_key", "")).strip())
        self._session_cache = []
        self._session_time = -1e9

    def validate_config(self):
        if not super().validate_config():
            return False
        if self.media_provider == "plex":
            return bool(self.plex_token and valid_url(self.plex_url))
        return bool(self.provider and self.provider.key and valid_url(self.provider.url))

    def _playing_items(self):
        if self.media_provider == "plex":
            return super()._playing_items()
        if not self.show_playing or not self.provider:
            return []
        now = time.monotonic()
        if now - self._session_time < 15:
            return self._session_cache
        self._session_time = now
        self._session_cache = []
        try:
            for row in self.provider.sessions():
                ids = row["identities"]
                if self._now_playing_user_keys and not self._now_playing_user_keys.intersection(x.casefold() for x in ids):
                    continue
                kind = row["kind"]
                # Tofa's summary does not always include media type.
                if kind == "unknown":
                    if not (self.filter_movies and self.filter_tv):
                        continue
                    kind = "movie"
                if not self._allowed_type(kind) or not (row["title"] or row["series"]):
                    continue
                item = PlexItem(source="NOW PLAYING", media_type=kind, title=row["title"], grandparent_title=row["series"], year=row["year"], index=row["episode"], parent_index=row["season"])
                item.plex_user = ids[0] if ids else ""
                item.showtime_media_id = row["media_id"]
                self._session_cache.append(item)
                if len(self._session_cache) >= self.recent_count:
                    break
            self.last_error = ""
        except HTTPError as exc:
            self.last_error = f"{self.media_provider} HTTP {exc.code}; check URL and API key permissions"
        except Exception as exc:
            self.last_error = f"{self.media_provider} playback request failed ({type(exc).__name__})"
        return self._session_cache

    def _load_image(self, item):
        if self.media_provider == "plex":
            return super()._load_image(item)
        if self.media_provider != "tofa" or not getattr(item, "showtime_media_id", ""):
            return None
        try:
            kind = "backdrop" if self.artwork_mode == "background" else "poster"
            path = "/api/v1/artwork/" + quote(item.showtime_media_id, safe="") + "/" + kind
            return Image.open(io.BytesIO(self.provider.read(path, 8*1024*1024))).convert("RGB")
        except Exception:
            return None

    def update(self):
        if self.media_provider == "plex":
            return super().update()
        self.last_update = time.time()
        items = self._playing_items()
        self.current_item = random.choice(items) if items else None
        self.current_image = self._load_image(self.current_item) if self.current_item else None

    def display(self, force_clear=False):
        if self.media_provider != "plex" and not self.current_item:
            return False
        return super().display(force_clear=force_clear)

    def get_info(self):
        info = super().get_info()
        info.update(media_provider=self.media_provider, presentation_version="2.0.0")
        return info
