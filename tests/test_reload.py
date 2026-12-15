"""Run with PYTHONPATH pointing to the LEDMatrix checkout."""
import unittest
from unittest.mock import MagicMock, patch

try:
    from manager_v19 import ShowtimePlugin
except ModuleNotFoundError as exc:
    if exc.name not in ("src", "PIL"):
        raise
    raise unittest.SkipTest("Requires the LEDMatrix runtime") from exc


class ReloadTests(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(enabled=True, media_provider="plex", plex_url="http://localhost",
                        plex_token="test", now_playing_users=["Example"])
        self.plugin = ShowtimePlugin("plex-showtime", self.cfg, MagicMock(width=320, height=32),
                                     MagicMock(), MagicMock())

    def test_filter_and_scroll(self):
        p = self.plugin
        p.current_item = p._active_scroll_item = object()
        p.current_image = object()
        old = p._scroll_generation
        p.on_config_change(dict(self.cfg, now_playing_users=[], title_scroll_speed=21))
        self.assertFalse(p._now_playing_user_keys)
        self.assertIsNone(p.current_item)
        self.assertIsNone(p.current_image)
        self.assertGreater(p._scroll_generation, old)
        self.assertEqual(p.title_scroll_speed, 21)

    def test_switch_and_refresh(self):
        p = self.plugin
        for name in ("tofa", "silo"):
            p._catalog_cache["old"] = True
            p._session_cache.append(object())
            cfg = dict(self.cfg, media_provider=name)
            cfg[name + "_url"] = "http://localhost"
            cfg[name + "_api_key"] = "test"
            p.on_config_change(cfg)
            self.assertEqual(p.provider.name, name)
            self.assertFalse(p._session_cache or p._catalog_cache)
            with patch.object(p.provider, "sessions", return_value=[]) as sessions:
                self.assertFalse(p.display())
                sessions.assert_called_once()
        p.on_config_change(self.cfg)
        self.assertIsNone(p.provider)
        self.assertEqual(p._now_playing_user_keys, {"example"})

    def test_invalid_or_unchanged_preserves_state(self):
        p = self.plugin
        item = p.current_item = object()
        for config in (self.cfg.copy(), dict(self.cfg, title_font_size="invalid"),
                       dict(self.cfg, media_provider="silo")):
            p.on_config_change(config)
            self.assertIs(p.current_item, item)
            self.assertEqual(p.config, self.cfg)
