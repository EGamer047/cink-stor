"""One-way remote upload recovery, using an isolated API and in-memory storage."""
import os
import unittest
from unittest.mock import patch

from app import main
import test_foundation as foundation


class RemoteRecovery(unittest.TestCase):
    setUp = foundation.Foundation.setUp

    def prepare(self):
        source = self.mount / "source"
        source.mkdir()
        self.path = source / "file.txt"
        self.path.write_bytes(b"new content")
        self.files = {"file.txt": b"old"}
        self.mode = "normal"
        case = self

        class Remote:
            def __init__(self, config):
                self.c = config

            def open(self):
                pass

            def close(self):
                pass

            def list(self, path):
                return [(name, False, len(data), 100) for name, data in case.files.items()]

        class Writer:
            def __init__(self, remote):
                pass

            def upload(self, path, stream, size):
                self.cancel = stream.cancel
                data = stream.read()
                if case.mode == "fail":
                    raise OSError("unavailable")
                case.files[path] = data[:-1] if case.mode == "short" else data
                if case.mode == "cancel":
                    stream.cancel.set()

            def move_new(self, src, dst):
                if dst in case.files:
                    raise FileExistsError()
                case.files[dst] = case.files.pop(src)
                if case.mode == "cancel_after_backup" and dst.startswith(".cink-conflict-"):
                    self.cancel.set()

            def remove_stage(self, path):
                del case.files[path]

        request = self.enterContext(foundation.server())
        cid = request("POST", "/api/connections", json=dict(name="target", protocol="sftp",
                      host="example.org", port=22, username="u", password="p", path="/")).json()["id"]
        self.jid = request("POST", "/api/jobs", json=dict(name="copy", source_type="local",
                           source_mount="media", source_path="source", dest_connection=cid,
                           verify_transfers=False, enabled=False)).json()["id"]
        self.enterContext(patch.object(main, "Remote", Remote))
        self.enterContext(patch.object(main.remote_write, "RemoteWriter", Writer))
        return request

    def test_short_stage_cannot_replace_destination_with_checksums_off(self):
        self.prepare()
        self.mode = "short"
        result = main.run_job(self.jid)
        self.assertEqual(self.files, {"file.txt": b"old"})
        self.assertEqual(result["status"], "error")
        self.mode = "normal"
        self.assertEqual(main.run_job(self.jid)["status"], "success")
        self.assertEqual(self.files["file.txt"], b"new content")

    def test_cancel_at_end_of_upload_preserves_destination(self):
        self.prepare()
        self.mode = "cancel"
        result = main.run_job(self.jid)
        self.assertEqual(self.files, {"file.txt": b"old"})
        self.assertEqual(result["status"], "cancelled")

    def test_retry_matching_file_clears_previous_failure_only_on_real_run(self):
        request = self.prepare()
        self.mode = "fail"
        self.assertEqual(main.run_job(self.jid)["status"], "error")
        failed = f"/api/jobs/{self.jid}/failed-files"
        self.files["file.txt"] = self.path.read_bytes()
        os.utime(self.path, (100, 100))
        self.assertEqual(main.run_job(self.jid, analyze=True)["counts"]["skipped"], 1)
        self.assertEqual(len(request("GET", failed).json()), 1)
        self.assertEqual(main.run_job(self.jid, retry_path="file.txt")["counts"]["skipped"], 1)
        self.assertEqual(request("GET", failed).json(), [])

    def test_cancel_after_backup_rolls_original_back(self):
        self.prepare()
        self.mode = "cancel_after_backup"
        result = main.run_job(self.jid)
        self.assertEqual(self.files, {"file.txt": b"old"})
        self.assertEqual(result["status"], "cancelled")
