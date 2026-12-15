"""Read-only media provider adapters for Showtime."""
import json
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit, quote
from urllib.error import HTTPError

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def valid_url(url):
    p = urlsplit(url)
    return p.scheme in ("http", "https") and bool(p.hostname) and not (p.username or p.password or p.query or p.fragment)

class Provider:
    def __init__(self, name, url, key):
        self.name, self.url, self.key = name, url.rstrip("/"), key
        self.profile_id = ""
        self.opener = build_opener(NoRedirect())

    def read(self, path, limit=4*1024*1024):
        if not valid_url(self.url) or not self.key:
            raise ValueError("Missing or invalid server URL/API key")
        if not path.startswith("/") or path.startswith("//"):
            raise ValueError("Invalid endpoint")
        req = Request(self.url + path, headers={"Authorization": "Bearer " + self.key, "Accept": "application/json, image/*"})
        if self.profile_id:
            req.add_header("X-Profile-Id", self.profile_id)
        with self.opener.open(req, timeout=8) as response:
            data = response.read(limit+1)
        if len(data) > limit:
            raise ValueError("Response too large")
        return data

    def artwork(self, media_id, kind):
        path = "/api/v1/artwork/" + quote(media_id, safe="") + "/" + kind
        limit = 8 * 1024 * 1024
        try:
            return self.read(path, limit)
        except HTTPError as error:
            # Tofa redirects to its own image cache. Never forward the key
            # to an absolute URL, a different endpoint or a second redirect.
            target = error.headers.get("Location", "")
            error.close()
            if error.code != 302 or not re.fullmatch(
                r"/cache/images/(?:backdrops|posters)/[a-zA-Z0-9_-]+[.](?:jpe?g|png|webp)", target, re.I
            ):
                raise
        return self.read(target, limit)

    def sessions(self):
        path, field = ("/api/v1/system/activity/now-playing", "sessions") if self.name == "tofa" else ("/api/v2/admin/sessions/summary?limit=100", "items")
        payload = json.loads(self.read(path))
        rows = payload.get(field) if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            raise ValueError("Unexpected playback response")
        return [normalize(self.name, row) for row in rows if isinstance(row, dict)]

def normalize(provider, row):
    def val(*keys):
        return next((str(row[k]).strip() for k in keys if row.get(k) is not None and str(row[k]).strip()), "")
    title = val("media_title", "title")
    series = val("series_title", "show_title")
    season = val("season_number", "season")
    episode = val("episode_number", "episode")
    kind = val("media_type", "item_type", "type").lower()
    if provider == "tofa" and not series:
        match = re.match(r"^(.+?)\s+(?:[-–—]\s+)?S(\d+)E(\d+)(?:\s*[-:–—]\s*(.*))?$", title, re.I)
        if match:
            series, season, episode, title = match.groups()
            title = title or ""
    if series or kind in ("episode", "tv", "show", "series", "tvshow"):
        kind = "episode"
    elif kind in ("movie", "film"):
        kind = "movie"
    elif not kind:
        kind = "unknown"
    identities = [val(k) for k in ("username", "profile_name", "user_id", "account_id")]
    media_id = val("media_id")
    return {"title": title, "series": series, "season": season, "episode": episode,
            "kind": kind, "year": val("year"), "identities": [x for x in identities if x],
            "media_id": media_id, "poster": val("poster_path"), "backdrop": val("backdrop_path"),
            "paused": row.get("is_paused") is True}
