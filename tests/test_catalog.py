import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock
from urllib.parse import parse_qs, urlsplit

from showtime_catalog import catalog_item, catalog_path, catalog_rows, silo_image, silo_match


class CatalogTests(unittest.TestCase):
    def test_sources(self):
        for server, path, latest in [('tofa', '/api/v1/media', 'added_at'), ('silo', '/api/v2/catalog', '-added_at')]:
            for source, order in [('library', 'random'), ('recently_added', latest)]:
                url = urlsplit(catalog_path(server, source, 20))
                self.assertEqual(url.path, path)
                self.assertEqual(parse_qs(url.query)['sort'], [order])
            self.assertIn('/history?', catalog_path(server, 'recently_played', 10))

    def test_tofa_show_and_history(self):
        row = {'title': 'Example', 'media_type': 'tv'}
        self.assertEqual(catalog_item(row)['media_type'], 'show')
        item = catalog_item(dict(row, episode_title='Pilot', season_number=1, episode_number=2))
        self.assertEqual((item['grandparent_title'], item['title'], item['index']), ('Example', 'Pilot', '2'))

    def test_silo_history(self):
        item = catalog_item(dict(series_title='Series', title='Pilot', type='episode', episode_number=1))
        self.assertEqual(item['grandparent_title'], 'Series')
        self.assertEqual(item['title'], 'Pilot')

    def test_silo_match(self):
        p = MagicMock()
        item = SimpleNamespace(media_type='episode', grandparent_title='Example')
        p.read.return_value = b'{"items":[{"title":"EXAMPLE","poster_url":"/image"}]}'
        self.assertEqual(silo_match(p, item)['poster_url'], '/image')
        p.read.return_value = b'{"items":[{"title":"Example"},{"title":"Example"}]}'
        self.assertEqual(silo_match(p, item), {})

    def test_signed_image(self):
        p = MagicMock(url='https://media.test')
        p.opener.open.return_value.__enter__.return_value.read.return_value = b'image'
        self.assertEqual(silo_image(p, '/api/v2/artwork/1?signature=x'), b'image')
        self.assertFalse(p.opener.open.call_args.args[0].has_header('Authorization'))
        for path in ['https://other.test/art', '//other.test/art', 'http://media.test/art']:
            with self.assertRaises(ValueError):
                silo_image(p, path)
        p.opener.open.assert_called_once()

    def test_empty_or_invalid(self):
        p = MagicMock()
        p.read.return_value = b'{"items":[]}'
        self.assertEqual(catalog_rows(p, '/list'), [])
        p.read.return_value = b'{"items":null}'
        with self.assertRaises(ValueError):
            catalog_rows(p, '/list')
