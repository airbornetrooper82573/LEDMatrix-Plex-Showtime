# Showtime

Plex, Tofa and Silo display plugin for [ChuckBuilds/LEDMatrix](https://github.com/ChuckBuilds/LEDMatrix), inspired by Tronbyt's Plex Showtime app.

## Showtime 2.1.1

Show what's playing on Plex, Tofa or Silo. When playback stops, rotate through recent additions, watch history and library picks. Long series titles and episode names scroll independently.

## Installation

Install this repository as a third-party LEDMatrix plugin using the LEDMatrix Plugin Manager, or place it in the appropriate LEDMatrix plugin repository directory for your installation.

Repository:

```text
https://github.com/airbornetrooper82573/LEDMatrix-Plex-Showtime
```

## Configuration
Choose one server. Saved settings for other servers are retained. Password fields mask credentials on screen. They do not encrypt stored settings or HTTP traffic.

- **Plex** uses the server URL and token. Its existing settings are unchanged.
- **Tofa** uses the direct server URL and a read-only key. Both movie and TV filters must be enabled for untyped playback. Tofa supplies artwork from its server cache.
- **Silo** uses an admin-owned account key with `admin:sessions:summary:read` for live sessions. For library and images grant `catalog:read`, and for history grant `watch:read`. Supply a separate profile key with those user scopes or use an account key with those scopes and a profile ID. For live artwork, Showtime looks up an unambiguous exact movie or series title. Signed URLs on the Silo server are supported. External storage URLs are skipped.

Now Playing takes priority. Enable Recently Added, Recently Played and Library individually for each server to rotate through idle content. These three options start off for Tofa and Silo. Recently Added uses the newest catalog entries, Library selects a random sample and Recently Played shows the connected profile's history. The Now Playing user filter applies only to live sessions. Leave that filter empty for all users. Under Advanced Settings, Recent Count controls the sample size and Balanced Rotation cycles between sources. Catalog results are cached for one minute.

Click Save Configuration. With LEDMatrix hot reload enabled, Showtime applies saved settings automatically on the next update or display turn. Invalid configurations keep the previous settings active. If the host watcher is disabled, restart the display service after saving. Install the entire plugin folder, including widgets/.

### Plex example

The internal plugin ID remains `plex-showtime` so existing installations keep their settings.

```json
{
  "plex-showtime": {
    "enabled": true,
    "display_duration": 20,
    "plex_url": "http://192.168.1.50:32400",
    "plex_token": "YOUR_PLEX_TOKEN",
    "show_playing": true,
    "show_recently_added": true,
    "show_recently_played": true,
    "show_library": true,
    "filter_movies": true,
    "filter_tv": true,
    "filter_music": false,
    "show_heading": true,
    "show_year": true,
    "show_summary": false,
    "layout": "auto",
    "artwork_mode": "auto",
    "recent_count": 20,
    "live_priority": false
  }
}
```

## Content Selection

When the plugin updates:

1. If `show_playing` is enabled and the selected server has an eligible session, an active session is selected.
2. Otherwise the plugin cycles through enabled sources, or shuffles them when Balanced Rotation is off.
3. A random eligible media item is selected from the chosen source.

## Layouts

### `auto`

Uses artwork + information on wide displays and full artwork on more compact displays.

### `artwork_info`

Shows cropped artwork on the left and metadata on the remaining display area.

### `full_artwork`

Fills the display with artwork and overlays the source and title.

## Artwork Modes

- `auto` — background art normally, poster/thumb when summaries are enabled
- `poster` — prefer Plex thumb/poster art
- `background` — prefer Plex background art

## Plex Token

You need the `X-Plex-Token` for your Plex account/server. Do not commit your real token to this repository. Enter it only in your local LEDMatrix configuration or Plugin Manager.

## Requirements

- LEDMatrix 2.0.0 or newer
- A reachable Plex, Tofa or Silo server and credentials for that server
- Pillow

## Change notes

### 2.1.1
- Apply saved settings automatically and clear stale sessions, artwork and catalog data.

### 2.1.0
- Add Tofa and Silo catalog and history sources, plus Silo signed artwork.

### 2.0.1
- Mask credentials, filter configuration controls by server and fix Tofa artwork and episode titles.

### 2.0.0
- Rename the plugin to Showtime and add Tofa and Silo Now Playing. The entry point is `manager_v19.py`.

### 1.9.1 — 2026-10-31
- Active entry point changed to `manager_v18.py` (the older `manager.py` is legacy and truncates text).
- Preserve existing full scrolling for long movie/show titles and independent TV episode-name scrolling using the persistent v1.7 session lifecycle.
- Avoid enabling LEDMatrix core scrolling-state mode, which caused text corruption on the user's five-panel P5 setup in the Home Assistant plugin; keep Plex's native time-based pixel offsets.
- Preserve v1.9.0 balanced rotation, artwork preferences, Now Playing user filtering, and display configuration.
- Physical playback test is required; the old `manager.py` is not the active runtime entry point.

## Initial Release Notes

Version `1.0.0` is the first working implementation. It intentionally uses only Plex APIs and artwork so there are no additional media metadata services to configure.

## Credits

Inspired by:

- ChuckBuilds LEDMatrix
- Tronbyt Plex Showtime
- Existing LEDMatrix Plex Marquee plugin patterns

## License

Intended for use with the LEDMatrix ecosystem. Add the license you prefer for redistribution before publishing broadly.
