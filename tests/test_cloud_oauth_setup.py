import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import HTTPException

from app import main, cloud_oauth
import test_foundation as foundation


class OAuthSetupTests(unittest.TestCase):
    setUp = foundation.Foundation.setUp

    @patch.dict(os.environ, {"CINK_PUBLIC_URL": "", "CINK_GDRIVE_CLIENT_ID": "",
                             "CINK_GDRIVE_CLIENT_SECRET": ""})
    def test_admin_setup_is_encrypted_and_never_returned(self):
        with foundation.server() as request:
            path = "/api/cloud/oauth/setup/gdrive"
            self.assertFalse(request("GET", path).json()["configured"])
            data = {"public_url": "http://localhost:8080", "client_id": "fixture-id",
                    "client_secret": "fixture-secret"}
            saved = request("PUT", path, json=data)
            saved.raise_for_status()
            self.assertNotIn("fixture-secret", saved.text)
            status = request("GET", path)
            self.assertNotIn("fixture-secret", status.text)
            self.assertTrue(status.json()["configured"])
            self.assertEqual(status.json()["redirect_uri"], "http://localhost:8080/api/cloud/oauth/gdrive/callback")
            with main.db() as db:
                value = json.loads(db.execute("SELECT value FROM preferences WHERE key=?",
                                              ("cloud_oauth_app:gdrive",)).fetchone()[0])
            self.assertNotIn("fixture-secret", value)
            self.assertEqual(json.loads(main.CIPHER.decrypt(value.encode()))["client_secret"], "fixture-secret")
            self.assertEqual(cloud_oauth.configuration("gdrive"), ("http://localhost:8080", "fixture-id", "fixture-secret"))
            for invalid in ("http://example.com", "https://user@example.com", "https://example.com/path",
                            "https://example.com?x=1", "https://example.com\\evil"):
                self.assertEqual(request("PUT", path, json={**data, "public_url": invalid}).status_code, 400)
            with patch.dict(os.environ, {"CINK_GDRIVE_CLIENT_ID": "env-id", "CINK_GDRIVE_CLIENT_SECRET": "env-secret",
                                         "CINK_PUBLIC_URL": "https://example.com"}):
                self.assertTrue(request("GET", path).json()["managed_by_env"])
                self.assertEqual(request("PUT", path, json=data).status_code, 409)
                self.assertEqual(cloud_oauth.configuration("gdrive"), ("https://example.com", "env-id", "env-secret"))

    def test_unauthenticated_setup_is_denied(self):
        with foundation.server(authenticated=False) as request:
            self.assertIn(request("GET", "/api/cloud/oauth/setup/gdrive").status_code, (401, 403))
            self.assertIn(request("PUT", "/api/cloud/oauth/setup/gdrive", json={
                "public_url": "https://example.com", "client_id": "id", "client_secret": "secret"
            }).status_code, (401, 403))

    @patch("app.cloud_oauth.owner_state", return_value=({"role": "general", "must_change": 0}, "session"))
    def test_non_admin_cannot_manage_setup(self, owner_state):
        with foundation.server():
            request = SimpleNamespace(cookies={"cink_session": "fixture"})
            with self.assertRaises(HTTPException) as error:
                cloud_oauth.setup_status("gdrive", request)
            self.assertEqual(error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
