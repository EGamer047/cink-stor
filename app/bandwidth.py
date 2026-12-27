"""Shared per-job transfer rate limiting."""
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from . import global_network


def period_ranges(start, end):
    """Split a daily window at midnight into half-open minute ranges."""
    def minutes(value):
        hour, minute = map(int, value.split(":"))
        return hour * 60 + minute
    if not start or not end or start == end:
        return []
    a, b = minutes(start), minutes(end)
    return [(a, b)] if a < b else [(x, y) for x, y in ((a, 1440), (0, b)) if x < y]


class BandwidthLimiter:
    def __init__(self, rate_kib=0, scheduled_kib=None, start=None, end=None, zone="UTC", periods=None):
        self.rate = rate_kib
        self.scheduled = scheduled_kib
        self.start = start
        self.end = end
        self.periods = periods if periods is not None else ([{"start": start, "end": end}] if start and end else [])
        self.zone = ZoneInfo(zone)
        self.lock = threading.Lock()
        self.next_slot = 0

    def job_rate(self):
        if self.scheduled is None or not self.periods:
            return self.rate
        now = datetime.now(self.zone).strftime("%H:%M")
        minute = int(now[:2]) * 60 + int(now[3:])
        active = any(a <= minute < b for p in self.periods for a, b in period_ranges(p["start"], p["end"]))
        return self.scheduled if active else self.rate

    def current_rate(self):
        rates = [rate for rate in (self.job_rate(), global_network.current_rate()) if rate]
        return min(rates) if rates else 0

    def wait(self, size, cancel):
        rate = self.job_rate()
        if rate:
            with self.lock:
                now = time.monotonic()
                self.next_slot = max(now, self.next_slot) + size / (rate * 1024)
                delay = self.next_slot - now
            if cancel:
                if cancel.wait(delay):
                    raise InterruptedError("Transfer cancelled")
            else:
                time.sleep(delay)
        global_network.global_limiter.wait(size, cancel)
