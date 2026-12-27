import unittest
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

from app import cloud_monitor as cm


class CloudFixture:
    def __init__(self, folders):
        self.folders = folders
        self.calls = []

    def list(self, path, timeout=None):
        self.calls.append((path, timeout))
        return self.folders[path]


class CloudMonitorTests(unittest.TestCase):
    job = {"include_patterns": "", "exclude_patterns": "ignored*"}

    def test_complete_recursive_fingerprint_is_order_independent(self):
        cloud = CloudFixture({"root": [("folder", True, 0, None), ("a", False, 3, 1),
                                       ("ignored.txt", False, 4, 1)],
                              "root/folder": [("b", False, 5, 2)]})
        first = cm.fingerprint(cloud, "/root", self.job)
        cloud.folders["root"].reverse()
        self.assertEqual(first, cm.fingerprint(cloud, "/root", self.job))
        self.assertTrue(all(timeout == 10 for _, timeout in cloud.calls))
        cloud.folders["root/folder"] = [("b", False, 5, 3)]
        self.assertNotEqual(first, cm.fingerprint(cloud, "/root", self.job))

    def test_incomplete_or_ambiguous_scan_never_returns_a_signature(self):
        for rows in ([("a", False, 3, None)], [("a", False, 3, 1), ("a", False, 2, 1)]):
            with self.assertRaises(ValueError):
                cm.fingerprint(CloudFixture({"": rows}), "", self.job)
        with patch.object(cm, "MAX_ENTRIES", 1), self.assertRaises(ValueError):
            cm.fingerprint(CloudFixture({"": [("a", False, 1, 1), ("b", False, 1, 1)]}), "", self.job)
        with patch.object(cm, "MAX_FOLDERS", 1), self.assertRaises(ValueError):
            cm.fingerprint(CloudFixture({"": [("folder", True, 0, None)]}), "", self.job)
        clock = iter((0, 0, 46)).__next__
        with self.assertRaises(ValueError):
            cm.fingerprint(CloudFixture({"": []}), "", self.job, clock=clock)

    def test_baseline_quiet_period_and_acknowledgment(self):
        monitor = cm.CloudMonitor()
        key = "job"
        monitor.due([key], 0)
        self.assertEqual(monitor.observe(key, b"a", 60, 0), (False, False))
        self.assertEqual(monitor.observe(key, b"b", 60, 60), (False, False))
        self.assertEqual(monitor.observe(key, b"c", 60, 120), (False, False))
        self.assertEqual(monitor.observe(key, b"c", 60, 180), (True, False))
        monitor.acknowledge(key)
        self.assertEqual(monitor.observe(key, b"c", 60, 240), (False, False))

    def test_failures_back_off_without_changing_baseline(self):
        monitor = cm.CloudMonitor()
        monitor.due(["a", "b"], 0)
        monitor.observe("a", b"original", 10, 0)
        monitor.observe("a", b"change", 10, 60)
        self.assertTrue(monitor.failed("a", 120))
        self.assertEqual(monitor.states["a"].baseline, b"original")
        self.assertEqual(monitor.due(["a", "b"], 180), "b")
        self.assertIsNone(monitor.due(["a"], 239))
        self.assertEqual(monitor.due(["a"], 240), "a")
        self.assertEqual(monitor.observe("a", b"change", 10, 240), (False, True))
        self.assertEqual(monitor.observe("a", b"change", 10, 300), (True, False))
        monitor.retain([])
        self.assertFalse(monitor.states)

    def test_failed_job_retries_and_stale_completion_cannot_acknowledge(self):
        monitor = cm.CloudMonitor()
        monitor.due(["job"], 0)
        monitor.observe("job", b"old", 10, 0)
        monitor.observe("job", b"new", 10, 60)
        state = monitor.begin("job")
        self.assertIsNone(monitor.due(["job"], 120))
        monitor.finish("job", state, False)
        self.assertEqual(monitor.states["job"].baseline, b"old")
        self.assertEqual(monitor.due(["job"], 120), "job")
        monitor.retain([])
        monitor.due(["job"], 120)
        monitor.finish("job", state, True)
        self.assertIsNone(monitor.states["job"].baseline)

    def test_scheduler_only_starts_after_a_stable_change(self):
        from app import main
        job = dict(id="job", name="Example", source_connection="connection", source_path="/root",
                   source_protocol="s3", include_patterns="", exclude_patterns="", watch_delay=10)
        @contextmanager
        def database():
            db = MagicMock()
            db.execute.return_value.fetchall.return_value = [job]
            yield db
        clock = MagicMock()
        clock.monotonic.side_effect = [0, 0, 60, 60, 120, 120]
        remote = MagicMock()
        with patch.object(main, "db", database), patch.object(main, "time", clock), patch.object(main, "SHUTTING_DOWN", False), \
                patch.object(main, "CLOUD_MONITOR", cm.CloudMonitor()), \
                patch.object(main, "connrow", return_value={}), patch.object(main, "Remote", return_value=remote), \
                patch.object(cm, "fingerprint", side_effect=[b"initial", b"new", b"new"]), \
                patch.object(main.threading, "Thread") as thread:
            main.check_cloud_folders()
            main.check_cloud_folders()
            thread.assert_not_called()
            main.check_cloud_folders()
            thread.assert_called_once()
            self.assertEqual(thread.call_args.kwargs["target"], main.run_cloud_watch_job)
            self.assertEqual(thread.call_args.kwargs["args"][0][0], "job")
            thread.return_value.start.assert_called_once()
        self.assertEqual(remote.close.call_count, 3)


if __name__ == "__main__":
    unittest.main()
