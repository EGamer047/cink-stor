import unittest
from unittest.mock import patch

from app import main, file_manager as fm
import test_foundation as foundation


class WebDAVFileManagerNames(unittest.TestCase):
    setUp = foundation.Foundation.setUp

    def test_webdav_colon_listing_and_nested_folder(self):
        class RemoteFixture:
            def __init__(self, settings):
                self.c = settings
            def open(self): pass
            def close(self): pass
            def list(self, path):
                return {"": [("Season: 1", True, 0, 100)],
                        "Season: 1": [("episode: 2.mkv", False, 3, 100)]}[path]

        with foundation.server() as request:
            cid = request("POST", "/api/connections", json=dict(name="test", protocol="webdav",
                host="example.org", username="reader", password="test")).json()["id"]
            with patch.object(main, "Remote", RemoteFixture):
                url = "/api/file-manager/list"
                root = request("GET", url, params=dict(kind="remote", id=cid))
                self.assertEqual(root.status_code, 200, root.text)
                self.assertEqual(root.json()["items"][0]["name"], "Season: 1")
                nested = request("GET", url, params=dict(kind="remote", id=cid, path="Season: 1"))
                self.assertEqual(nested.status_code, 200, nested.text)
                self.assertEqual(nested.json()["items"][0]["name"], "episode: 2.mkv")

    def test_colon_exception_does_not_allow_local_paths_or_traversal(self):
        for path in ("a:b", "../escape", "/absolute", "a\\b"):
            with self.assertRaises(main.HTTPException):
                fm.relative(path)
        for path in ("../escape", "/absolute", "a\\b"):
            with self.assertRaises(main.HTTPException):
                fm.relative(path, allow_colon=True)
