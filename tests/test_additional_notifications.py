import hashlib
import hmac
import importlib.util
import json
import socket
import unittest
from unittest.mock import MagicMock, patch

from app import notification_providers as notices


class AdditionalNotificationTests(unittest.TestCase):
    def test_webhook_rejects_unsafe_urls_and_short_secrets(self):
        for url in ("http://example.com/", "https://user@example.com/", "https://example.com/?secret=x",
                    "https://example.com:8443/", "https://example.com/#fragment"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                notices.validate("webhook", {"url": url})
        with self.assertRaises(ValueError):
            notices.validate("webhook", {"token": "short"})

    def test_webhook_rejects_private_and_mixed_dns(self):
        for addresses in (["127.0.0.1"], ["169.254.169.254"], ["8.8.8.8", "10.0.0.1"], ["::1"]):
            rows = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443)) for ip in addresses]
            with self.subTest(addresses=addresses), patch.object(socket, "getaddrinfo", return_value=rows):
                with self.assertRaises(ValueError):
                    notices.public_address("example.com")

    def test_webhook_pins_tls_and_signs_exact_body_without_redirects(self):
        config = {"url": "https://example.com/events", "token": "a" * 32}
        with patch.object(notices, "public_address", return_value="8.8.8.8"), \
             patch.object(notices.time, "time", return_value=1234), \
             patch.object(notices.urllib3, "HTTPSConnectionPool") as factory:
            pool = factory.return_value
            pool.urlopen.return_value.status = 204
            notices.send("webhook", config, "hello ✓")
            self.assertEqual(factory.call_args.args[0], "8.8.8.8")
            self.assertEqual(factory.call_args.kwargs["assert_hostname"], "example.com")
            args = pool.urlopen.call_args.kwargs
            self.assertFalse(args["redirect"])
            body = args["body"]
            self.assertEqual(json.loads(body)["message"], "hello ✓")
            sig = hmac.new(config["token"].encode(), b"1234." + body, hashlib.sha256).hexdigest()
            self.assertEqual(args["headers"]["X-Cink-Signature"], "t=1234,v1=" + sig)
            pool.close.assert_called_once()

    def test_webhook_failure_is_redacted(self):
        with patch.object(notices, "public_address", return_value="8.8.8.8"), \
             patch.object(notices.urllib3, "HTTPSConnectionPool") as factory:
            factory.return_value.urlopen.side_effect = RuntimeError("secret detail")
            with self.assertRaisesRegex(ValueError, "^Webhook delivery failed\\.$"):
                notices.send("webhook", {"url": "https://example.com/", "token": "x" * 32}, "test")

    def test_sns_validation_and_redaction(self):
        config = {"target": "arn:aws:sns:us-east-1:123456789012:alerts", "access_key": "AKIA" + "A" * 16,
                  "token": "secret", "enabled": True}
        notices.validate("sns", config)
        public = notices.public_config("sns", config)
        self.assertTrue(public["configured"])
        self.assertEqual(public["target"], "")
        self.assertNotIn("token", public)
        self.assertNotIn("access_key", public)
        with self.assertRaises(ValueError):
            notices.validate("sns", dict(config, target="https://example.com"))

class AdditionalNotificationSettingsTests(unittest.TestCase):
    def setUp(self):
        import test_foundation as foundation
        foundation.Foundation.setUp(self)

    def test_clear_removes_only_selected_integration(self):
        import test_foundation as foundation
        from app import main
        with foundation.server() as request:
            for provider, data in (
                ("telegram", {"enabled": True, "target": "123", "token": "secret-token"}),
                ("webhook", {"enabled": True, "url": "https://example.com/events", "token": "x" * 32}),
            ):
                response = request("PUT", "/api/settings/notifications/" + provider, json=data)
                self.assertEqual(response.status_code, 200, response.text)
            response = request("DELETE", "/api/settings/notifications/telegram")
            self.assertEqual(response.status_code, 200)
            configs = main.notification_config()
            self.assertNotIn("telegram", configs)
            self.assertEqual(configs["webhook"]["token"], "x" * 32)
            self.assertEqual(request("DELETE", "/api/settings/notifications/unknown").status_code, 404)
            self.assertEqual(request("DELETE", "/api/settings/notifications/telegram").status_code, 200)

    def test_settings_preserve_sns_secrets_without_returning_them(self):
        import test_foundation as foundation
        from app import main
        config = {"enabled": True, "target": "arn:aws:sns:us-east-1:123456789012:alerts",
                  "access_key": "AKIA" + "A" * 16, "token": "secret"}
        with foundation.server() as request:
            url = "/api/settings/notifications/sns"
            request("PUT", url, json=config).raise_for_status()
            public = request("GET", "/api/settings").json()["notifications"]["sns"]
            self.assertTrue(public["configured"])
            self.assertNotIn(config["access_key"], str(public))
            self.assertNotIn(config["token"], str(public))
            request("PUT", url, json={"enabled": False}).raise_for_status()
            saved = main.notification_config()["sns"]
            self.assertEqual(saved["access_key"], config["access_key"])
            self.assertEqual(saved["token"], config["token"])
            self.assertEqual(saved["target"], config["target"])

class SnsSigningTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("botocore"), "botocore is not installed")
    def test_sns_signs_fixed_region_endpoint(self):
        config = {"target": "arn:aws:sns:us-east-1:123456789012:alerts.fifo",
                  "access_key": "AKIA" + "A" * 16, "token": "secret"}
        with patch.object(notices.requests, "post", return_value=MagicMock(status_code=200)) as post:
            notices.send("sns", config, "hello")
            self.assertEqual(post.call_args.args[0], "https://sns.us-east-1.amazonaws.com/")
            args = post.call_args.kwargs
            self.assertFalse(args["allow_redirects"])
            self.assertIn("AWS4-HMAC-SHA256", args["headers"]["Authorization"])
            self.assertIn(b"MessageGroupId=CinkStor", args["data"])
            self.assertNotIn("secret", str(args["headers"]))


if __name__ == "__main__":
    unittest.main()
