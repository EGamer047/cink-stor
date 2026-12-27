import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from app import notification_providers as notices
from app.path_index import PathIndex


class PathIndexTests(unittest.TestCase):
    def test_membership_and_cleanup(self):
        index = PathIndex()
        directory = Path(index.directory.name)
        try:
            for i in range(10000):
                index.add(f"folder/{i}")
            index.add("folder/1")
            self.assertIn("folder/9999", index)
            self.assertNotIn("folder/missing", index)
        finally:
            index.close()
        self.assertFalse(directory.exists())

    def test_failed_creation_cleans_directory(self):
        directory = tempfile.TemporaryDirectory()
        path = Path(directory.name)
        with patch("app.path_index.tempfile.TemporaryDirectory", return_value=directory), \
             patch("app.path_index.sqlite3.connect", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                PathIndex()
        self.assertFalse(path.exists())


class NotificationTests(unittest.TestCase):
    def test_webhook_hosts_are_restricted(self):
        for provider, url in [
            ("discord", "https://discord.com/api/webhooks/123/secret"),
            ("slack", "https://hooks.slack.com/services/a/b/c"),
            ("teams", "https://example.logic.azure.com/workflows/test?sig=secret"),
        ]:
            self.assertTrue(notices.webhook_url(provider, url))
            self.assertFalse(notices.webhook_url(provider, "https://evil.example/api/webhooks/123/secret"))
        self.assertFalse(notices.webhook_url("slack", "https://hooks.slack.com.evil.example/services/a"))

    def test_email_rejects_header_injection(self):
        with self.assertRaises(ValueError):
            notices.validate("email", {"smtp_from": "user@example.org\r\nBcc: victim@example.org"})

    def test_delivery_adapters_do_not_follow_redirects(self):
        configs = {
            "discord": {"token": "https://discord.com/api/webhooks/123/secret"},
            "slack": {"token": "https://hooks.slack.com/services/a/b/c"},
            "teams": {"token": "https://example.logic.azure.com/workflows/test?sig=secret"},
            "ntfy": {"target": "test-topic", "url": "https://ntfy.sh"},
            "pushover": {"token": "secret", "target": "user"},
        }
        with patch.object(notices.requests, "post", return_value=MagicMock(status_code=200)) as post:
            for provider, config in configs.items():
                notices.validate(provider, dict(config, enabled=True))
                notices.send(provider, config, "Test")
                self.assertFalse(post.call_args.kwargs["allow_redirects"])
        with patch.object(notices.requests, "post", return_value=MagicMock(status_code=302)):
            with self.assertRaises(ValueError):
                notices.send("ntfy", configs["ntfy"], "Test")

    def test_smtp_requires_tls(self):
        config = {"token": "password", "target": "to@example.org", "smtp_host": "smtp.example.org",
                  "smtp_username": "user", "smtp_from": "from@example.org", "smtp_port": 587}
        with patch.object(notices.smtplib, "SMTP") as smtp:
            notices.send("email", config, "Test")
            client = smtp.return_value
            client.starttls.assert_called_once()
            client.login.assert_called_once_with("user", "password")
            client.send_message.assert_called_once()
