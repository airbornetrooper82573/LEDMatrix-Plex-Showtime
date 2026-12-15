"""Read-only catalog, history and signed Silo artwork support."""
import json
from urllib.parse import urlencode, urlsplit
from urllib.request import Request


def catalog_path(server, source, count, category=None):
    limit = min(100, max(1, count))
    if server == "tofa":
        if source == "recently_played":
            return f"/api/v1/watch/history?limit={limit}"
        params = dict(per_page=limit, available_only="true", order="desc",
                      sort="added_at" if source == "recently_added" else "random")
        if category:
            params["media_type"] = category
        return "/api/v1/media?" + urlencode(params)
    if source == "recently_played":
        return f"/api/v2/history?limit={limit}&image_size=small"
    return "/api/v2/catalog?" + urlencode(dict(
        limit=limit, type={"tv": "series", "movie": "movie"}.get(category, "video"),
        sort="-added_at" if source == "recently_added" else "random", image_size="small"))


def catalog_rows(provider, path):
    data = json.loads(provider.read(path))
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("Missing catalog items")
    return [row for row in data["items"] if isinstance(row, dict)]


def catalog_item(row):
    kind = str(row.get("media_type") or row.get("type") or "").lower()
    title = row.get("title") or ""
    series = row.get("series_title") or ""
    if row.get("episode_title") or row.get("episode_number") is not None:
        if kind in ("tv", "series", "show"):
            series, title = series or title, row.get("episode_title") or ""
        kind = "episode"
    elif kind in ("series", "tv"):
        kind = "show"
    return dict(media_type=kind, title=title, grandparent_title=series,
                parent_index=str(row.get("season_number") or ""),
                index=str(row.get("episode_number") or ""),
                year=str(row.get("year") or row.get("release_date") or "")[:4],
                summary=row.get("overview") or "")


def silo_match(provider, item):
    # Session summaries lack IDs. Refuse ambiguous remakes instead of guessing.
    series = item.media_type == "episode"
    title = item.grandparent_title if series else item.title
    if not title:
        return {}
    params = dict(q=title, type="series" if series else "movie", limit=20, image_size="small")
    rows = catalog_rows(provider, "/api/v2/catalog?" + urlencode(params))
    matches = [row for row in rows if (row.get("title") or "").casefold() == title.casefold()]
    return matches[0] if len(matches) == 1 else {}


def silo_image(provider, url):
    # Signed images need no account credentials. Accept only the configured origin.
    base = urlsplit(provider.url)
    target = urlsplit(url)
    if not target.scheme and not target.netloc and url.startswith("/") and not url.startswith("//"):
        url = f"{base.scheme}://{base.netloc}" + url
        target = urlsplit(url)
    if (target.scheme, target.netloc) != (base.scheme, base.netloc) or not target.path.startswith("/"):
        raise ValueError("Unexpected artwork origin")
    with provider.opener.open(Request(url, headers={"Accept": "image/*"}), timeout=8) as response:
        data = response.read(8388609)
    if len(data) > 8388608:
        raise ValueError("Oversized artwork")
    return data
