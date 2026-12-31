import os
import time
import unittest
from unittest.mock import patch

import requests
import test_foundation as foundation
from app import job_access, main, resource_access
from app.database import connect, initialize


class RoleWorkflows(unittest.TestCase):
    setUp = foundation.Foundation.setUp

    def test_restart_cleans_legacy_grants_without_opening_empty_policies(self):
        initialize(self.db, self.cipher)
        malformed = [("truncated", "[2,"), ("wrong-type", '"2"'), ("mixed", '[2,"3"]')]
        with connect(self.db) as c:
            # Model a database from before cleanup, including a temporarily disabled account.
            c.execute("PRAGMA user_version=30")
            c.execute("""INSERT INTO owner(id,username,password_hash,must_change,enabled,role)
                         VALUES(4,'paused','unused',0,0,'general')""")
            c.execute("""INSERT INTO job_access VALUES('old-job','[]','[2,3]','admin')""")
            c.executemany("INSERT INTO job_access VALUES(?,'[]',?,'admin')", malformed)
            c.execute("""INSERT INTO resource_access VALUES('mount','media','["network"]','[2,4,3]','network')""")

        for _ in range(2):
            initialize(self.db, self.cipher)
            with connect(self.db) as c:
                self.assertEqual(job_access.policy(c, "old-job"), {
                    "everyone": False, "roles": [], "users": [], "authority": "admin"})
                self.assertEqual(resource_access.policy(c, "mount", "media"), {
                    "everyone": False, "roles": ["network"], "users": [4], "authority": "network"})
                for job, raw in malformed:
                    stored = c.execute("SELECT users FROM job_access WHERE job_id=?", (job,)).fetchone()
                    self.assertEqual(stored["users"], raw)

    def test_deleting_account_preserves_editable_restricted_policies(self):
        with patch.dict(os.environ, {"CINK_BACKUP_DIR": str(self.root / "backups")}), foundation.server() as admin:
            admin("PUT", "/api/settings/resource-access", json={"enabled": True}).raise_for_status()
            with main.db() as c:
                c.execute("INSERT INTO jobs(id,name,created) VALUES(?,?,?)", ("shared", "Shared", time.time()))
            ids = []
            for username in ("departing", "remaining"):
                response = admin("POST", "/api/users", json={"username": username, "password": "initial-pass-123"})
                response.raise_for_status()
                ids.append(response.json()["id"])
            routes = ("/api/jobs/shared/access", "/api/mounts/media/access")
            for route in routes:
                admin("PUT", route, json={"everyone": False, "roles": ["network"], "users": ids}).raise_for_status()

            admin("DELETE", f"/api/users/{ids[0]}").raise_for_status()
            for route in routes:
                with self.subTest(route=route):
                    editor = admin("GET", route).json()
                    policy = editor["policy"]
                    self.assertFalse(policy["everyone"])
                    self.assertEqual(policy["roles"], ["network"])
                    self.assertEqual(policy["authority"], "admin")
                    saved = admin("PUT", route, json=policy)
                    self.assertEqual(saved.status_code, 200, saved.text)
                    self.assertCountEqual(policy["users"], [editor["current_user_id"], ids[1]])

    def test_profile_reader_and_theme_writer_role_change(self):
        with patch.dict(os.environ, {"CINK_BACKUP_DIR": str(self.root / "backups")}), \
                foundation.server() as admin, requests.Session() as user:
            user.trust_env = False
            user.headers["X-Cink-Request"] = "1"
            role = admin("POST", "/api/security/roles", json={
                "name": "Theme editor", "permissions": {"settings.profile": "read", "settings.theme": "write"}})
            role.raise_for_status()
            account = admin("POST", "/api/users", json={
                "username": "tester", "password": "initial-pass-123", "role": role.json()["id"]})
            account.raise_for_status()
            base = account.url.removesuffix("/api/users")
            user.post(base + "/api/auth/login", json={
                "username": "tester", "password": "initial-pass-123"}, timeout=5).raise_for_status()
            user.post(base + "/api/auth/password", json={"username": "tester",
                "current_password": "initial-pass-123", "password": "changed-pass-123"}, timeout=5).raise_for_status()
            self.assertEqual(user.get(base + "/api/users", timeout=5).status_code, 403)
            settings = user.get(base + "/api/settings", timeout=5).json()
            self.assertEqual(settings["profile"]["display_name"], "tester")
            self.assertNotIn("notifications", settings)
            self.assertEqual(user.put(base + "/api/settings/profile", json={
                "display_name": "Example", "email": ""}, timeout=5).status_code, 403)
            user.put(base + "/api/settings/theme", json={"theme": "light"}, timeout=5).raise_for_status()
            self.assertEqual(user.get(base + "/api/settings/theme", timeout=5).json()["theme"], "light")
            self.assertEqual(admin("GET", "/api/settings/theme").json()["theme"], "dark")
            admin("PATCH", f"/api/users/{account.json()['id']}", json={"role": "general"}).raise_for_status()
            self.assertEqual(user.get(base + "/api/settings", timeout=5).status_code, 401)
