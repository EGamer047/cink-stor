"""Process-wide shared transfer budget and deployment visibility settings."""
import os
import threading
import time


def api_performance_enabled():
    """Deployment flag, enabled by default for existing installations."""
    return os.environ.get("CINK_API_PERFORMANCE_ENABLED", "true").strip().lower() in {
        "1", "true", "yes", "on",
    }


class SharedBandwidth:
    """A cancellable token bucket shared by all jobs in this process.

    A small bounded burst keeps transfers efficient without allowing one large
    write to bypass the cap. Waiting callers do not reserve future capacity.
    """
    BURST = 16 * 1024

    def __init__(self):
        self.lock = threading.Lock()
        self.rate = 0
        self.tokens = 0.0
        self.updated = time.monotonic()

    def configure(self, rate_kib):
        if isinstance(rate_kib, bool) or not isinstance(rate_kib, int) or not 0 <= rate_kib <= 2_147_483_647:
            raise ValueError("Bandwidth must be a non-negative integer in KiB/s.")
        with self.lock:
            self.rate = rate_kib
            self.tokens = 0.0
            self.updated = time.monotonic()

    def current_rate(self):
        with self.lock:
            return self.rate

    def wait(self, size, cancel=None):
        remaining = size
        while remaining > 0:
            if cancel and cancel.is_set():
                raise InterruptedError("Transfer cancelled")
            amount = min(remaining, self.BURST)
            while True:
                if cancel and cancel.is_set():
                    raise InterruptedError("Transfer cancelled")
                with self.lock:
                    if not self.rate:
                        return
                    now = time.monotonic()
                    speed = self.rate * 1024
                    self.tokens = min(self.BURST, self.tokens + (now - self.updated) * speed)
                    self.updated = now
                    if self.tokens >= amount:
                        self.tokens -= amount
                        break
                    delay = min((amount - self.tokens) / speed, 0.1)
                if cancel:
                    if cancel.wait(delay):
                        raise InterruptedError("Transfer cancelled")
                else:
                    time.sleep(delay)
            remaining -= amount


global_limiter = SharedBandwidth()


def configure(rate_kib):
    global_limiter.configure(rate_kib)


def restore(preference):
    """Apply saved settings, including limits disabled without losing their rate."""
    rate = preference("global_bandwidth_kib", 0)
    configure(rate if preference("global_bandwidth_enabled", bool(rate)) else 0)


def current_rate():
    return global_limiter.current_rate()
