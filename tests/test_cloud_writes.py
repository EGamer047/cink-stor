import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.cloud_sources import CloudSource, is_writable
from app.remote_write import RemoteWriter


def connection(anonymous=False):
    config = ({"provider": "AWS", "anonymous": "true"} if anonymous else
              {"provider": "AWS", "access_key_id": "test", "secret_access_key": "test"})
    return {"protocol": "s3", "path": "/", "password": json.dumps(config)}


class CloudWriteTests(unittest.TestCase):
    def test_anonymous_and_invalid_config_cannot_write(self):
        self.assertFalse(is_writable("s3", connection(True)["password"]))
        self.assertFalse(is_writable("s3", "{}"))
        self.assertTrue(is_writable("s3", connection()["password"]))
        source = CloudSource(connection(True))
        with self.assertRaisesRegex(ValueError, "Anonymous"):
            source.require_write()
        with self.assertRaisesRegex(ValueError, "Anonymous"):
            source.upload(".cink-upload-test", io.BytesIO(b"x"), 1)

    def test_move_keeps_original_when_verification_fails(self):
        source = CloudSource(connection())
        with patch.object(source, "list", return_value=[]), \
             patch.object(source, "content_hash", side_effect=[b"original", b"wrong"]), \
             patch.object(source, "mutate") as mutate:
            with self.assertRaisesRegex(ValueError, "changed"):
                source.move_new("stage", "final")
        self.assertEqual(mutate.call_count, 1)
        self.assertEqual(mutate.call_args.args[0], "copyto")

    @unittest.skipUnless(shutil.which("rclone"), "rclone executable unavailable")
    def test_rclone_staging_and_verified_move(self):
        with tempfile.TemporaryDirectory() as directory:
            source = CloudSource(connection())
            source.open()
            try:
                # The local alias exercises the same command path without cloud credentials.
                source.config.write_text("[cink]\ntype = alias\nremote = " + directory + "\n", encoding="utf8")
                source.upload(".cink-upload-test", io.BytesIO(b"sample data"), 11)
                source.move_new(".cink-upload-test", "final.txt")
                self.assertEqual((Path(directory) / "final.txt").read_bytes(), b"sample data")
                self.assertFalse((Path(directory) / ".cink-upload-test").exists())
                source.upload(".cink-upload-other", io.BytesIO(b"other"), 5)
                with self.assertRaisesRegex(ValueError, "already exists"):
                    source.move_new(".cink-upload-other", "final.txt")
                self.assertEqual((Path(directory) / "final.txt").read_bytes(), b"sample data")
                self.assertTrue((Path(directory) / ".cink-upload-other").exists())
            finally:
                source.close()
