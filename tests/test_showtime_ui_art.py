import json
import unittest
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import patch

from showtime_providers import Provider, normalize


class ShowtimeTests(unittest.TestCase):
    def test_episode(self):
        for sep in (' - ', ' – ', ' — ', ' '):
            row = normalize('tofa', {'media_title': 'X-Men' + sep + 'S37E14 - A - B'})
            self.assertEqual((row['series'], row['title'], row['episode']), ('X-Men', 'A - B', '14'))

    def test_local_cache(self):
        provider = Provider('tofa', 'http://localhost', 'test')
        path = '/cache/images/backdrops/123abc.jpg'
        err = HTTPError('url', 302, '', {'Location': path}, None)
        with patch.object(provider, 'read', side_effect=[err, b'image']) as read:
            self.assertEqual(provider.artwork('id', 'backdrop'), b'image')
            read.assert_called_with(path, 8388608)

    def test_reject_non_cache(self):
        provider = Provider('tofa', 'http://localhost', 'test')
        for path in ('//other', 'https://other', '/cache/images/posters/../x.jpg', '/api/v1/system'):
            err = HTTPError('url', 302, '', {'Location': path}, None)
            with patch.object(provider, 'read', side_effect=err) as read:
                with self.assertRaises(HTTPError):
                    provider.artwork('id', 'poster')
                self.assertEqual(read.call_count, 1)

    def test_settings(self):
        root = Path(__file__).resolve().parents[1]
        props = json.loads((root / 'config_schema.json').read_text())['properties']
        for key in ('plex_token', 'silo_api_key', 'tofa_api_key'):
            self.assertEqual(props[key]['x-widget'], 'password-input')
        self.assertTrue((root / 'widgets' / (props['plex_url']['x-widget'] + '.js')).exists())
