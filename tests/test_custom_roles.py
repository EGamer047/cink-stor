import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests
from cryptography.fernet import Fernet
from test_foundation import server


class CustomRoleTests(unittest.TestCase):
    def test_role_grants_are_enforced_and_revoked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mount = root / "media"
            mount.mkdir()
            env = {"APP_DATA_DIR": str(root / "data"), "SYNC_MOUNTS": str(mount),
                   "CREDENTIAL_KEY": Fernet.generate_key().decode(), "CINK_BACKUP_DIR": str(root / "backups")}
            with patch.dict(os.environ, env), server() as admin, requests.Session() as client:
                client.trust_env = False
                client.headers["X-Cink-Request"] = "1"
                base = admin("GET", "/health").url.removesuffix("/health")
                role = admin("POST", "/api/security/roles", json={"name": "Observer", "permissions": {
                    "sync": "read", "files": "read", "settings.network": "read", "settings.security": "read"}})
                self.assertEqual(role.status_code, 200, role.text)
                rid = role.json()["id"]
                user = admin("POST", "/api/users", json={"username": "observer", "role": rid,
                             "password": "initial-password-123"})
                user.raise_for_status()
                client.post(base + "/api/auth/login", json={"username": "observer",
                            "password": "initial-password-123"}).raise_for_status()
                client.post(base + "/api/auth/password", json={"username": "observer",
                            "current_password": "initial-password-123", "password": "changed-password-123"}).raise_for_status()
                session = client.get(base + "/api/auth/session").json()
                self.assertEqual(session["permissions"]["sync"], "read")
                self.assertEqual(client.get(base + "/api/jobs").status_code, 200)
                self.assertEqual(client.post(base + "/api/jobs", json={}).status_code, 403)
                location = {"kind": "local", "id": "media", "path": "file.txt"}
                destination = {"kind": "local", "id": "media", "path": ""}
                self.assertEqual(client.post(base + "/api/file-manager/action", json={
                    "action": "copy", "source": location, "destination": destination}).status_code, 403)
                self.assertEqual(client.post(base + "/api/file-manager/transfers", json={
                    "action": "copy", "sources": [location], "destination": destination}).status_code, 403)
                self.assertEqual(client.put(base + "/api/settings/resource-access", json={
                    "enabled": True}).status_code, 403)
                self.assertEqual(client.get(base + "/api/users").status_code, 403)
                self.assertEqual(client.get(base + "/api/security/roles").status_code, 403)
                self.assertEqual(client.get(base + "/api/security/resource-policies").status_code, 200)
                settings = client.get(base + "/api/settings").json()
                self.assertNotIn("notifications", settings)
                self.assertEqual(client.get(base + "/api/settings/usage").status_code, 200)
                self.assertEqual(client.put(base + "/api/settings/general", json={}).status_code, 403)
                self.assertEqual(admin("DELETE", f"/api/security/roles/{rid}").status_code, 409)
                admin("PUT", f"/api/security/roles/{rid}", json={"name": "Observer",
                      "permissions": {"files": "write"}}).raise_for_status()
                self.assertEqual(client.get(base + "/api/jobs").status_code, 401)
                client.post(base + "/api/auth/login", json={"username": "observer",
                            "password": "changed-password-123"}).raise_for_status()
                status = client.get(base + "/api/status")
                status.raise_for_status()
                self.assertEqual(status.json()["active"], [])
                self.assertEqual(status.json()["progress"], {})
                self.assertEqual(status.json()["traffic"], [0] * 60)
                self.assertEqual(client.get(base + "/api/jobs").status_code, 403)
                admin("PATCH", f"/api/users/{user.json()['id']}", json={"role": "general"}).raise_for_status()
                self.assertEqual(admin("DELETE", f"/api/security/roles/{rid}").status_code, 200)

    def test_invalid_permissions_and_builtin_mutation_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            mount = Path(tmp) / "media"
            mount.mkdir()
            with patch.dict(os.environ, {"APP_DATA_DIR": str(Path(tmp) / "data"), "SYNC_MOUNTS": str(mount),
                "CREDENTIAL_KEY": Fernet.generate_key().decode(), "CINK_BACKUP_DIR": str(Path(tmp) / "backups")
            }), server() as admin:
                self.check_invalid_roles(admin)

    def check_invalid_roles(self, admin):
            for permissions in ({"unknown": "read"}, {"sync": "admin"}, {}):
                self.assertEqual(admin("POST", "/api/security/roles", json={
                    "name": "Invalid", "permissions": permissions}).status_code, 400)
            self.assertEqual(admin("PUT", "/api/security/roles/admin", json={
                "name": "Other", "permissions": {"sync": "read"}}).status_code, 404)
            self.assertEqual(admin("POST", "/api/users", json={"username": "baduser",
                "password": "initial-password-123", "role": "custom:missing"}).status_code, 400)

    def test_restricted_resources_cannot_be_mutated_or_browsed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            media = root / "media"
            (media / "private").mkdir(parents=True)
            (media / "visible").mkdir()
            with patch.dict(os.environ, {"APP_DATA_DIR": str(root / "data"), "SYNC_MOUNTS": str(media),
                "CREDENTIAL_KEY": Fernet.generate_key().decode(), "CINK_BACKUP_DIR": str(root / "backups")
            }), server() as admin, requests.Session() as client:
                client.trust_env = False
                client.headers["X-Cink-Request"] = "1"
                base = admin("GET", "/health").url.removesuffix("/health")
                role = admin("POST", "/api/security/roles", json={"name": "Editor", "permissions": {
                    "sources": "write", "directories": "write", "files": "write", "sync": "write",
                    "settings.security": "write"}}).json()["id"]
                admin("POST", "/api/users", json={"username": "editor", "role": role,
                      "password": "initial-password-123"}).raise_for_status()
                directory = admin("POST", "/api/directories", json={"name": "Private", "mount": "media",
                                  "path": "private"}).json()["id"]
                public = admin("POST", "/api/directories", json={"name": "Public", "mount": "media",
                               "path": ""}).json()["id"]
                source_data = {"name": "Private source", "protocol": "sftp", "host": "example.invalid",
                               "username": "reader", "path": "/", "password": "secret"}
                source = admin("POST", "/api/connections", json=source_data).json()["id"]
                admin("PUT", "/api/settings/resource-access", json={"enabled": True, "strict": True}).raise_for_status()
                for route in (f"/api/directories/{directory}/access", f"/api/connections/{source}/access"):
                    admin("PUT", route, json={"everyone": False, "roles": []}).raise_for_status()
                visible_dir = admin("POST", "/api/directories", json={"name": "Visible", "mount": "media",
                                   "path": "visible"}).json()["id"]
                admin("PUT", f"/api/directories/{visible_dir}/access", json={
                    "everyone": False, "roles": [role]}).raise_for_status()
                second_admin = admin("POST", "/api/users", json={"username": "secondadmin",
                    "role": "admin", "password": "initial-password-123"})
                second_admin.raise_for_status()
                with requests.Session() as other:
                    other.trust_env = False
                    other.headers["X-Cink-Request"] = "1"
                    other.post(base + "/api/auth/login", json={"username": "secondadmin",
                        "password": "initial-password-123"}).raise_for_status()
                    other.post(base + "/api/auth/password", json={"username": "secondadmin",
                        "current_password": "initial-password-123", "password": "changed-password-123"}).raise_for_status()
                    policies = other.get(base + "/api/security/resource-policies")
                    policies.raise_for_status()
                    hidden = {(p["kind"], p["id"]) for p in policies.json()["policies"]}
                    self.assertNotIn(("directory", directory), hidden)
                    self.assertNotIn(("directory", visible_dir), hidden)
                    self.assertNotIn(("source", source), hidden)
                client.post(base + "/api/auth/login", json={"username": "editor",
                            "password": "initial-password-123"}).raise_for_status()
                client.post(base + "/api/auth/password", json={"username": "editor",
                            "current_password": "initial-password-123", "password": "changed-password-123"}).raise_for_status()
                policies = client.get(base + "/api/security/resource-policies")
                policies.raise_for_status()
                visible = {(p["kind"], p["id"]) for p in policies.json()["policies"]}
                self.assertIn(("directory", visible_dir), visible)
                self.assertNotIn(("directory", directory), visible)
                self.assertNotIn(("source", source), visible)
                self.assertEqual(client.get(base + f"/api/file-manager/list?kind=remote&id={source}").status_code, 404)
                self.assertEqual(client.post(base + f"/api/connections/{source}/test").status_code, 404)
                self.assertEqual(client.delete(base + f"/api/connections/{source}").status_code, 404)
                self.assertEqual(client.put(base + f"/api/connections/{source}", json=source_data).status_code, 404)
                self.assertEqual(client.delete(base + f"/api/directories/{directory}").status_code, 404)
                self.assertEqual(client.put(base + f"/api/directories/{directory}", json={
                    "name": "Other", "mount": "media", "path": ""}).status_code, 404)
                self.assertEqual(client.put(base + "/api/settings/resource-access", json={
                    "enabled": False, "confirm_wipe": True}).status_code, 403)
                self.assertEqual(client.put(base + f"/api/directories/{public}/access", json={
                    "everyone": False, "roles": ["admin"]}).status_code, 403)
                client.put(base + f"/api/directories/{public}/access", json={
                    "everyone": False, "roles": ["general"]}).raise_for_status()

    def test_credentials_cannot_be_retargeted_without_reentry(self):
        with tempfile.TemporaryDirectory() as tmp:
            mount = Path(tmp) / "media"
            mount.mkdir()
            with patch.dict(os.environ, {
            "APP_DATA_DIR": str(Path(tmp) / "data"), "SYNC_MOUNTS": str(mount),
            "CREDENTIAL_KEY": Fernet.generate_key().decode(), "CINK_BACKUP_DIR": str(Path(tmp) / "backups")
            }), server() as admin:
                self.check_credentials(admin)

    def check_credentials(self, admin):
            admin("PUT", "/api/settings/notifications/gotify", json={
                "enabled": True, "url": "https://example.com", "token": "secret"}).raise_for_status()
            self.assertEqual(admin("PUT", "/api/settings/notifications/gotify", json={
                "enabled": True, "url": "https://other.example.com"}).status_code, 400)
            admin("PUT", "/api/settings/notifications/gotify", json={
                "enabled": True, "url": "https://other.example.com", "token": "new-secret"}).raise_for_status()
            data = {"name": "Source", "protocol": "sftp", "host": "example.invalid",
                    "username": "reader", "path": "/", "password": "secret"}
            cid = admin("POST", "/api/connections", json=data).json()["id"]
            data.pop("password")
            self.assertEqual(admin("PUT", f"/api/connections/{cid}", json=dict(data, path="/other")).status_code, 400)
            self.assertEqual(admin("PUT", f"/api/connections/{cid}", json=dict(data, verify_tls=False)).status_code, 400)
            self.assertEqual(admin("POST", f"/api/connections/{cid}/preview",
                                   json=dict(data, verify_tls=False)).status_code, 400)
            self.assertEqual(admin("POST", f"/api/connections/browse?connection_id={cid}",
                                   json=dict(data, verify_tls=False)).status_code, 400)
