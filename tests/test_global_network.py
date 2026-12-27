import io
import os
import threading
import time
import unittest
from unittest.mock import patch

from app import bandwidth, global_network, remote_sync


class GlobalNetworkTests(unittest.TestCase):
    def tearDown(self):
        global_network.configure(0)

    def test_environment_flag(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(global_network.api_performance_enabled())
        for value, expected in (("false", False), ("0", False), ("YES", True), ("invalid", False)):
            with patch.dict(os.environ, {"CINK_API_PERFORMANCE_ENABLED": value}):
                self.assertEqual(global_network.api_performance_enabled(), expected)

    def test_validation_and_composition(self):
        for value in (-1, True, "5", 2**31):
            with self.assertRaises(ValueError):
                global_network.configure(value)
        global_network.configure(100)
        self.assertEqual(bandwidth.BandwidthLimiter(rate_kib=50).current_rate(), 50)
        self.assertEqual(bandwidth.BandwidthLimiter(rate_kib=200).current_rate(), 100)
        self.assertEqual(bandwidth.BandwidthLimiter().current_rate(), 100)
        self.assertEqual(bandwidth.BandwidthLimiter(rate_kib=50, scheduled_kib=25,
                         start="00:00", end="23:59").job_rate() in (25, 50), True)

    def test_concurrent_jobs_share_budget(self):
        global_network.configure(64)
        start = time.monotonic()
        threads = [threading.Thread(target=bandwidth.BandwidthLimiter().wait,
                                    args=(16 * 1024, None)) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(5)
            self.assertFalse(thread.is_alive())
        elapsed = time.monotonic() - start
        self.assertGreaterEqual(elapsed, 0.45)
        self.assertLess(elapsed, 4)

    def test_cancel_and_reconfigure_do_not_leave_reservations(self):
        global_network.configure(1)
        cancel = threading.Event()
        timer = threading.Timer(0.03, cancel.set)
        timer.start()
        try:
            with self.assertRaises(InterruptedError):
                bandwidth.BandwidthLimiter().wait(16384, cancel)
        finally:
            timer.join()
        global_network.configure(0)
        bandwidth.BandwidthLimiter().wait(16384, None)

    def test_remote_digest_uses_shared_limiter(self):
        limiter = unittest.mock.Mock()
        sink = remote_sync.DigestSink(threading.Event(), io.BytesIO(), limiter=limiter)
        self.assertEqual(sink.write(b"sample"), 6)
        limiter.wait.assert_called_once()
        self.assertEqual(limiter.wait.call_args.args[0], 6)


if __name__ == "__main__":
    unittest.main()
