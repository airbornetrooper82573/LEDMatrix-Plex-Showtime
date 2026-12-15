import unittest
from unittest.mock import patch
from showtime_providers import Provider, normalize, valid_url

class ProviderTests(unittest.TestCase):
    def test_tofa(self):
        provider = Provider("tofa", "http://localhost:33333", "test")
        with patch.object(provider, "read", return_value=b'{"sessions":[{"media_title":"Example S02E04","username":"sam","user_id":"123"}],"downloads":[{}]}') as read:
            row = provider.sessions()[0]
            read.assert_called_once_with("/api/v1/system/activity/now-playing")
        self.assertEqual((row["series"], row["season"], row["episode"]), ("Example", "02", "04"))
        self.assertEqual(row["identities"], ["sam", "123"])

    def test_silo(self):
        provider = Provider("silo", "http://localhost:8090", "test")
        with patch.object(provider, "read", return_value=b'{"count":1,"items":[{"media_title":"Pilot","media_type":"episode","series_title":"Example","season_number":1,"episode_number":1,"user_id":"abc"}]}'):
            row = provider.sessions()[0]
        self.assertEqual(row["kind"], "episode")
        self.assertEqual(row["identities"], ["abc"])

    def test_empty_and_invalid(self):
        provider = Provider("silo", "http://localhost:8090", "test")
        with patch.object(provider, "read", return_value=b'{"items":[]}'):
            self.assertEqual(provider.sessions(), [])
        with patch.object(provider, "read", return_value=b'{}'):
            with self.assertRaises(ValueError):
                provider.sessions()

    def test_urls(self):
        self.assertTrue(valid_url("https://example.test"))
        self.assertFalse(valid_url("https://user:secret@example.test"))
        self.assertFalse(valid_url("file:///etc/passwd"))

if __name__ == "__main__":
    unittest.main()
