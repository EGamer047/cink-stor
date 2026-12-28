import json
import os
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from app import main
import test_foundation as foundation


class CloudOAuthHTTPTests(unittest.TestCase):
    setUp = foundation.Foundation.setUp

    def test_browser_callback_and_encrypted_source_save(self):
        config = json.dumps({"token": json.dumps({"access_token": "fixture-access", "refresh_token": "fixture-refresh"})})
        with patch.dict(os.environ, {"CINK_PUBLIC_URL": "http://127.0.0.1:8080",
                                    "CINK_GDRIVE_CLIENT_ID": "fixture-client",
                                    "CINK_GDRIVE_CLIENT_SECRET": "fixture-secret"}), \
                patch("app.cloud_oauth.exchange", return_value=config), foundation.server() as request:
            start = request("POST", "/api/cloud/oauth/gdrive/start")
            start.raise_for_status()
            handle = start.json()["connection_id"]
            state = parse_qs(urlsplit(start.json()["authorization_url"]).query)["state"][0]
            callback = request("GET", "/api/cloud/oauth/gdrive/callback",
                               params={"state": state, "code": "fixture-code"},
                               headers={"Sec-Fetch-Site": "cross-site"})
            callback.raise_for_status()
            self.assertNotIn("fixture-refresh", callback.text)
            self.assertEqual(request("GET", "/api/cloud/oauth/connections/" + handle).json()["status"], "connected")
            saved = request("POST", "/api/connections", json={"name": "Fixture drive", "protocol": "gdrive",
                            "host": "cloud.invalid", "username": "rclone", "path": "/", "oauth_connection_id": handle})
            saved.raise_for_status()
            with main.db() as db:
                encrypted = db.execute("SELECT password FROM connections WHERE id=?", (saved.json()["id"],)).fetchone()[0]
            self.assertNotIn("fixture-refresh", encrypted)
            self.assertEqual(main.CIPHER.decrypt(encrypted.encode()).decode(), config)
            self.assertNotIn("fixture-refresh", request("GET", "/api/connections").text)


if __name__ == "__main__":
    unittest.main()
