import base64
import json
import unittest
from unittest.mock import MagicMock, patch

from app.cloud_links import resolve


class CloudLinksTest(unittest.TestCase):
    def test_google_folder_and_resource_key(self):
        config = json.dumps({'token': '{"access_token":"test"}'})
        self.assertEqual(resolve('gdrive', 'https://drive.google.com/drive/u/1/folders/abc_123?resourcekey=key-1', config),
                         {'root_folder_id': 'abc_123', 'resource_key': 'key-1'})
        with self.assertRaises(ValueError):
            resolve('gdrive', 'https://drive.google.com.evil.test/drive/folders/abc', config)

    @patch('app.cloud_links.requests.get')
    def test_onedrive_resolves_only_through_graph(self, get):
        response = MagicMock()
        response.status_code = 200
        response.iter_content.return_value = [b'{"id":"folder","folder":{},"parentReference":{"driveId":"drive"}}']
        get.return_value.__enter__.return_value = response
        config = json.dumps({'token': '{"access_token":"test"}', 'drive_id': 'old', 'drive_type': 'personal'})
        link = 'https://1drv.ms/f/example'
        self.assertEqual(resolve('onedrive', link, config), {'root_folder_id': 'folder', 'drive_id': 'drive'})
        url = get.call_args.args[0]
        self.assertTrue(url.startswith('https://graph.microsoft.com/v1.0/shares/u!'))
        self.assertIn(base64.urlsafe_b64encode(link.encode()).decode().rstrip('='), url)
        self.assertFalse(get.call_args.kwargs['allow_redirects'])

    def test_rejects_untrusted_and_insecure_links(self):
        config = json.dumps({'token': '{"access_token":"test"}', 'drive_id': 'd', 'drive_type': 'personal'})
        for link in ('http://1drv.ms/f/x', 'https://127.0.0.1/x', 'https://1drv.ms@evil.test/x'):
            with self.assertRaises(ValueError):
                resolve('onedrive', link, config)
