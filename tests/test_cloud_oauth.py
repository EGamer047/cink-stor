import base64
import hashlib
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from fastapi import HTTPException, Response
from app import cloud_oauth
from app.schemas import ConnectionUpdate


class Reply:
    status_code = 200

    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def json(self):
        return self.body


class CloudOAuthTests(unittest.TestCase):
    def setUp(self):
        cloud_oauth._pending.clear()
        cloud_oauth._grants.clear()
        self.env = patch.dict(os.environ, {
            "CINK_PUBLIC_URL": "https://cink.example",
            "CINK_GDRIVE_CLIENT_ID": "google-client",
            "CINK_GDRIVE_CLIENT_SECRET": "google-secret",
            "CINK_ONEDRIVE_CLIENT_ID": "ms-client",
            "CINK_ONEDRIVE_CLIENT_SECRET": "ms-secret",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.request = SimpleNamespace(cookies={"cink_session": "session-one"})

    def begin(self, provider):
        response = Response()
        data = cloud_oauth.start(provider, self.request, response)
        cookie = response.headers["set-cookie"].split(";", 1)[0].split("=", 1)[1]
        callback_request = SimpleNamespace(cookies={cloud_oauth.BINDING_COOKIE: cookie})
        params = parse_qs(urlsplit(data["authorization_url"]).query)
        self.assertEqual(params["redirect_uri"], [f"https://cink.example/api/cloud/oauth/{provider}/callback"])
        self.assertEqual(params["code_challenge_method"], ["S256"])
        self.assertNotIn("secret", data["authorization_url"])
        state = params["state"][0]
        verifier = cloud_oauth._pending[state]["verifier"]
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        self.assertEqual(params["code_challenge"], [challenge])
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertIn("SameSite=lax", response.headers["set-cookie"])
        return state, data["connection_id"], callback_request

    @patch("app.cloud_oauth.requests.post", return_value=Reply({
        "access_token": "access", "refresh_token": "refresh", "expires_in": 3600, "token_type": "Bearer"
    }))
    def test_google_connection_is_session_bound_and_single_use(self, exchange):
        state, handle, callback_request = self.begin("gdrive")
        self.assertEqual(cloud_oauth.status(handle, self.request), {"status": "pending"})
        response = cloud_oauth.callback("gdrive", callback_request, state, "code")
        self.assertNotIn(b"refresh", response.body)
        self.assertEqual(cloud_oauth.status(handle, self.request), {"status": "connected"})
        token = json.loads(json.loads(cloud_oauth.credential(handle, "gdrive", self.request))["token"])
        self.assertEqual(token["refresh_token"], "refresh")
        self.assertEqual(len(exchange.call_args.kwargs["data"]["code_verifier"]), 43)
        with self.assertRaises(HTTPException):
            cloud_oauth.callback("gdrive", callback_request, state, "code")
        with self.assertRaises(HTTPException):
            cloud_oauth.status(handle, SimpleNamespace(cookies={"cink_session": "session-two"}))
        with self.assertRaises(HTTPException):
            cloud_oauth.credential(handle, "onedrive", self.request)

    @patch("app.cloud_oauth.requests.post", return_value=Reply({
        "access_token": "access", "refresh_token": "refresh", "expires_in": 3600
    }))
    @patch("app.cloud_oauth.requests.get", return_value=Reply({"id": "drive-id", "driveType": "personal"}))
    def test_onedrive_discovers_drive(self, get, post):
        state, handle, callback_request = self.begin("onedrive")
        cloud_oauth.callback("onedrive", callback_request, state, "code")
        config = json.loads(cloud_oauth.credential(handle, "onedrive", self.request))
        self.assertEqual((config["drive_id"], config["drive_type"]), ("drive-id", "personal"))
        self.assertEqual(get.call_args.args[0], "https://graph.microsoft.com/v1.0/me/drive")

    @patch("app.cloud_oauth.exchange")
    def test_stolen_state_without_browser_binding_is_rejected(self, exchange):
        state, handle, callback_request = self.begin("gdrive")
        with self.assertRaises(HTTPException):
            cloud_oauth.callback("gdrive", SimpleNamespace(cookies={}), state, "code")
        exchange.assert_not_called()
        self.assertIn(state, cloud_oauth._pending)
        cloud_oauth.callback("gdrive", callback_request, state, error="denied")
        self.assertEqual(cloud_oauth.status(handle, self.request), {"status": "error"})

    def test_configuration_requires_https_or_loopback(self):
        for url in ("http://cink.example", "https://cink.example/path", "https://user@cink.example"):
            with patch.dict(os.environ, {"CINK_PUBLIC_URL": url}):
                self.assertIsNone(cloud_oauth.configuration("gdrive"))
        with patch.dict(os.environ, {"CINK_PUBLIC_URL": "http://127.0.0.1:8080"}):
            self.assertIsNotNone(cloud_oauth.configuration("gdrive"))

    def test_mega_password_is_obscured_over_stdin(self):
        from app.main import connection_input
        settings = ConnectionUpdate(name="Mega", protocol="mega", host="cloud.invalid",
                                   username="rclone", mega_credentials={"user": "a@example.com", "pass": "secret"})
        with patch("subprocess.run", return_value=SimpleNamespace(stdout="obscured\n")) as run:
            result = connection_input(settings, self.request)
        self.assertEqual(run.call_args.args[0], ["rclone", "obscure", "-"])
        self.assertEqual(run.call_args.kwargs["input"], "secret\n")
        self.assertEqual(json.loads(result["password"]), {"user": "a@example.com", "pass": "obscured"})

    def test_folder_cannot_change_onedrive_account(self):
        from app.main import connection_input
        settings = ConnectionUpdate(name="Drive", protocol="onedrive", host="cloud.invalid", username="rclone",
                                   cloud_folder={"root_folder_id": "folder", "drive_id": "other"})
        saved = {"password": json.dumps({"token": "{}", "drive_id": "mine", "drive_type": "personal"})}
        with self.assertRaises(HTTPException):
            connection_input(settings, self.request, saved)


if __name__ == "__main__":
    unittest.main()
