import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from app.cloud_sources import CloudSource, parse_config, process_blocks
from app.security import check_provider


class CloudSources(unittest.TestCase):
    def connection(self, protocol="s3", password=None):
        return {"protocol": protocol, "host": "cloud.invalid", "username": "rclone", "port": 443,
                "path": "/bucket", "verify_tls": True,
                "password": password or json.dumps({"provider": "AWS", "access_key_id": "test",
                                                     "secret_access_key": "secret"})}

    def test_provider_configs(self):
        for protocol, config in {
            "gdrive": {"token": '{"access_token":"test"}'},
            "onedrive": {"token": '{"access_token":"test"}', "drive_id": "id", "drive_type": "personal"},
            "mega": {"user": "test@example.invalid", "pass": "obscured"},
            "s3": {"provider": "AWS", "access_key_id": "test", "secret_access_key": "secret"},
        }.items():
            with self.subTest(protocol=protocol):
                raw = json.dumps(config)
                self.assertEqual(parse_config(protocol, raw), config)
                check_provider(self.connection(protocol, raw))

    def test_aws_credential_json(self):
        expected = {"provider": "AWS", "access_key_id": "key", "secret_access_key": "secret", "session_token": "token"}
        credentials = {"AccessKeyId": "key", "SecretAccessKey": "secret", "SessionToken": "token", "Expiration": "later"}
        for raw in (credentials, {"Credentials": credentials},
                    {"aws_access_key_id": "key", "aws_secret_access_key": "secret", "aws_session_token": "token"}):
            self.assertEqual(parse_config("s3", json.dumps(raw)), expected)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            parse_config("s3", json.dumps({"AccessKeyId": "key", "access_key_id": "other"}))
        with self.assertRaisesRegex(ValueError, "valid JSON"):
            parse_config("s3", "{")
        with self.assertRaises(ValueError):
            parse_config("s3", json.dumps({**expected, "config_file": "evil"}))

    def test_reject_unknown_options_and_injection(self):
        for config in ({"token": "{}", "config_file": "evil"}, {"token": "{}\n[evil]"},
                       {"token": "not json"}):
            with self.assertRaises(ValueError):
                parse_config("gdrive", json.dumps(config))
        with self.assertRaises(HTTPException):
            check_provider(dict(self.connection(), host="evil.invalid"))
        with self.assertRaises(ValueError):
            parse_config("s3", json.dumps({"provider": "Other", "access_key_id": "a",
                                           "secret_access_key": "b", "endpoint": "http://localhost"}))

    @patch("app.cloud_sources.shutil.which", return_value="rclone")
    def test_anonymous_s3_has_no_credentials(self, _which):
        raw = '{"provider":"AWS","anonymous":"true"}'
        self.assertEqual(parse_config("s3", raw)["anonymous"], "true")
        source = CloudSource(self.connection("s3", raw))
        source.open()
        self.addCleanup(source.close)
        self.assertNotIn("anonymous", source.config.read_text(encoding="utf8"))
        for config in ('{"provider":"AWS"}', '{"provider":"AWS","anonymous":"true","access_key_id":"x"}'):
            with self.assertRaises(ValueError):
                parse_config("s3", config)

    @patch("app.cloud_sources.shutil.which", return_value="rclone")
    def test_private_config_cleanup_and_refresh(self, _which):
        original = self.connection("gdrive", json.dumps({"token": '{"access_token":"old"}'}))
        saved = []
        remote = CloudSource(original, lambda c, raw: saved.append(json.loads(raw)))
        remote.open()
        config = remote.config
        self.assertTrue(config.is_file())
        with remote.session():
            config.write_text('[cink]\ntype = drive\ntoken = {"access_token":"new"}\n', encoding="utf8")
        remote.close()
        self.assertFalse(config.exists())
        self.assertEqual(json.loads(saved[0]["token"])["access_token"], "new")

    @patch("app.cloud_sources.shutil.which", return_value="rclone")
    @patch("app.cloud_sources.process_blocks")
    def test_listing_and_safe_arguments(self, run, _which):
        run.return_value = iter([b'[{"Name":"file.txt","IsDir":false,"Size":4,"ModTime":"2025-01-01T00:00:00Z"}]'])
        remote = CloudSource(self.connection())
        remote.open()
        self.addCleanup(remote.close)
        self.assertEqual(remote.list("folder")[0][:3], ("file.txt", False, 4))
        args, _kwargs = run.call_args
        self.assertEqual(args[0][-2:], ["--", "cink:bucket/folder"])
        self.assertNotIn("secret", str(args[0]))
        self.assertNotIn("RCLONE_CONFIG", args[1])
        with self.assertRaises(HTTPException):
            remote.path("../outside")

    @patch("app.cloud_sources.shutil.which", return_value="rclone")
    @patch("app.cloud_sources.process_blocks")
    def test_duplicate_names_fail_closed(self, run, _which):
        run.return_value = iter([b'[{"Name":"same","IsDir":true},{"Name":"same","IsDir":false}]'])
        remote = CloudSource(self.connection())
        remote.open()
        self.addCleanup(remote.close)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            remote.list("")

    @patch("app.cloud_sources.shutil.which", return_value="rclone")
    @patch("app.cloud_sources.process_blocks", side_effect=subprocess.TimeoutExpired("secret", 1))
    def test_errors_do_not_expose_secrets(self, _run, _which):
        remote = CloudSource(self.connection())
        remote.open()
        self.addCleanup(remote.close)
        with self.assertRaisesRegex(ValueError, "Cloud folder listing failed"):
            remote.list("")

    def test_stream_process_timeout_and_exit(self):
        self.assertEqual(b"".join(process_blocks([sys.executable, "-c", "print('hello')"], os.environ.copy())).strip(), b"hello")
        with self.assertRaisesRegex(ValueError, "timed out"):
            list(process_blocks([sys.executable, "-c", "import time; time.sleep(2)"], os.environ.copy(), .05))
        with self.assertRaisesRegex(ValueError, "operation failed"):
            list(process_blocks([sys.executable, "-c", "raise SystemExit(1)"], os.environ.copy()))

    @patch("app.cloud_sources.shutil.which", return_value="rclone")
    def test_stale_sessions_reload_rotated_token(self, _which):
        initial = json.dumps({"token": '{"access_token":"old"}'})
        stored = [initial]
        def save(connection, raw):
            self.assertEqual(connection["password"], stored[0])
            stored[0] = raw
        def load(_id, _protocol):
            return stored[0]
        c = dict(self.connection("gdrive", initial), id="test")
        first, second = CloudSource(c, save, load), CloudSource(c, save, load)
        first.open(); second.open()
        self.addCleanup(first.close); self.addCleanup(second.close)
        with first.session():
            first.config.write_text('[cink]\ntype=drive\ntoken={"access_token":"new"}\n', encoding="utf8")
        with second.session():
            self.assertIn("new", second.config.read_text(encoding="utf8"))
        stored[0] = json.dumps({"token": '{"access_token":"another-account"}'})
        with self.assertRaisesRegex(ValueError, "changed during operation"):
            with second.session():
                self.fail("Changed connection must not be used mid-transfer")
