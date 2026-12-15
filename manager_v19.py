"""Showtime v2: reuse the v1.9.1 renderer with read-only providers."""
import io
from showtime_catalog import catalog_path, catalog_rows, catalog_item, silo_match, silo_image
import time
from urllib.error import HTTPError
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
        self.catalog = self.provider
        self._catalog_cache = {}
        if self.provider:
            for source in ("recently_added", "recently_played", "library"):
                setattr(self, "show_" + source, bool(config.get(self.media_provider + "_" + source, False)))
            if self.media_provider == "silo":
                profile_key = (config.get("silo_profile_key") or "").strip()
                self.catalog = Provider("silo", self.provider.url, profile_key or self.provider.key)
                self.catalog.profile_id = (config.get("silo_profile_id") or "").strip()
        self._session_cache = []
        self._session_time = -1e9

    def on_config_change(self, new_config):
        """LEDMatrix serializes this callback with update and display."""
        if new_config == self.config:
            return
        # Construct separately so a malformed setting cannot leave the active
        # renderer half-switched. Constructors also reset artwork and caches.
        try:
            candidate = type(self)(self.plugin_id, dict(new_config), self.display_manager,
                                   self.cache_manager, self.plugin_manager)
            if candidate.enabled and not candidate.validate_config():
                raise ValueError("Invalid provider configuration")
        except (ValueError, TypeError, AttributeError, OverflowError):
            self.logger.warning("Showtime rejected invalid settings; keeping the previous configuration")
            return

        # A marquee runs outside the core lock. Invalidate its generation,
        # retaining both locks and the generation counter across the swap.
        if self._active_scroll_thread is not None or self._active_scroll_item is not None:
            self._stop_scroll_session()
        state = vars(candidate).copy()
        for key in ("_scroll_lock", "_session_lock", "_scroll_generation"):
            state.pop(key)
        vars(self).update(state)
        self.logger.info("Showtime settings reloaded: provider=%s, viewer filters=%d",
                         self.media_provider, len(self._now_playing_user_keys))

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

    def _catalog_items(self, source, label):
        now = time.monotonic()
        stamp, cached = self._catalog_cache.get(source, (-1e9, []))
        if now - stamp < 60:
            return cached
        category = None if self.filter_tv == self.filter_movies else ("tv" if self.filter_tv else "movie")
        path = catalog_path(self.media_provider, source, self.recent_count, category)
        items = []
        try:
            for row in catalog_rows(self.catalog, path):
                fields = catalog_item(row)
                if not self._allowed_type(fields["media_type"]) or not (fields["title"] or fields["grandparent_title"]):
                    continue
                item = PlexItem(source=label, **fields)
                item.showtime_media_id = str(row.get("media_id") or row.get("id") or "")
                item.catalog_row = row
                items.append(item)
        except (OSError, ValueError, TypeError) as exc:
            self.last_error = f"{self.media_provider} {source}: {getattr(exc, 'code', type(exc).__name__)}"
            self.logger.warning("Showtime %s", self.last_error)
        self._catalog_cache[source] = (now, items)
        return items

    def _recently_added_items(self):
        if self.media_provider == "plex":
            return super()._recently_added_items()
        return self._catalog_items("recently_added", "RECENTLY ADDED")

    def _recently_played_items(self):
        if self.media_provider == "plex":
            return super()._recently_played_items()
        return self._catalog_items("recently_played", "RECENTLY PLAYED")

    def _library_items(self):
        if self.media_provider == "plex":
            return super()._library_items()
        return self._catalog_items("library", "FROM YOUR LIBRARY")

    def _load_image(self, item):
        if self.media_provider == "plex":
            return super()._load_image(item)
        if self.media_provider == "silo":
            row = getattr(item, "catalog_row", None)
            if row is None:
                try:
                    row = silo_match(self.catalog, item)
                except (OSError, ValueError, TypeError):
                    return None
            kinds = ("poster", "backdrop") if self.artwork_mode == "poster" else ("backdrop", "poster")
            for kind in kinds:
                for prefix in ("series_", ""):
                    url = row.get(prefix + kind + "_url")
                    if not url:
                        continue
                    try:
                        with Image.open(io.BytesIO(silo_image(self.catalog, url))) as image:
                            return image.convert("RGB")
                    except (OSError, ValueError, Image.DecompressionBombError):
                        continue
            return None
        if self.media_provider != "tofa" or not getattr(item, "showtime_media_id", ""):
            return None
        kinds = ("poster", "backdrop") if self.artwork_mode == "poster" else ("backdrop", "poster")
        for kind in kinds:
            try:
                data = self.provider.artwork(item.showtime_media_id, kind)
                with Image.open(io.BytesIO(data)) as image:
                    return image.convert("RGB")
            except (OSError, ValueError, Image.DecompressionBombError):
                continue
        return None

    def update(self):
        if self.media_provider == "plex":
            return super().update()
        self.last_update = time.time()
        self.current_item = self._choose_item()
        if self.last_error.startswith("Plex connected"):
            self.last_error = ""
        self.current_image = self._load_image(self.current_item) if self.current_item else None

    def display(self, force_clear=False):
        # A save may land between the scheduled update and this display slot.
        # Keep network calls out of the configuration watcher.
        if not self.enabled:
            return False
        if not self.last_update and self.current_item is None:
            self.update()
        if self.media_provider != "plex" and not self.current_item:
            return False
        return super().display(force_clear=force_clear)

    def get_info(self):
        info = super().get_info()
        info.update(media_provider=self.media_provider, presentation_version="2.1.1")
        return info
