"""Bounded, process-local polling for cloud source changes.

Only complete scans can establish or change a baseline. Provider failures never
look like deletions. Polls are serialized and spread fairly across jobs.
"""
import hashlib
import json
import posixpath
import threading
import time
from dataclasses import dataclass

from .security import component
from .storage import selected

POLL_SECONDS = 60
MAX_FOLDERS = 2000
MAX_ENTRIES = 20000
SCAN_SECONDS = 45


def fingerprint(remote, root, job, clock=time.monotonic):
    """Hash metadata for selected entries, failing closed on incomplete scans."""
    deadline = clock() + SCAN_SECONDS
    digest = hashlib.sha256()
    pending = [""]
    folders = entries = 0
    while pending:
        if clock() > deadline:
            raise ValueError("Cloud monitoring scan exceeded its time budget.")
        relative = pending.pop()
        folders += 1
        if folders > MAX_FOLDERS:
            raise ValueError("Cloud monitoring scan exceeded its folder budget.")
        path = posixpath.join(root.strip("/"), relative).strip("/")
        rows = remote.list(path, timeout=10)
        if clock() > deadline:
            raise ValueError("Cloud monitoring scan exceeded its time budget.")
        entries += len(rows)
        if entries > MAX_ENTRIES:
            raise ValueError("Cloud monitoring scan exceeded its entry budget.")
        names = set()
        for name, directory, size, mtime in sorted(rows, key=lambda row: row[0]):
            component(name)
            if name in names:
                raise ValueError("Cloud monitoring found duplicate names.")
            names.add(name)
            child = posixpath.join(relative, name)
            if not selected(job, child, directory):
                continue
            if not directory and (size is None or mtime is None):
                raise ValueError("Cloud monitoring requires file size and modification time.")
            record = [child, bool(directory), None if directory else size, None if directory else mtime]
            digest.update(json.dumps(record, ensure_ascii=True, separators=(",", ":")).encode("ascii") + b"\n")
            if directory:
                pending.append(child)
    return digest.digest()


@dataclass
class State:
    last_poll: float = float("-inf")
    baseline: bytes | None = None
    candidate: bytes | None = None
    changed_at: float | None = None
    failed: bool = False
    failures: int = 0
    inflight: bool = False


class CloudMonitor:
    """One scan per tick, with oldest-first scheduling and quiet-period debounce."""
    def __init__(self):
        self.states = {}
        self.lock = threading.RLock()

    def retain(self, keys):
        with self.lock:
            self.states = {key: state for key, state in self.states.items() if key in keys}

    def due(self, keys, now):
        with self.lock:
            for key in keys:
                self.states.setdefault(key, State())
            due = [key for key in keys if not self.states[key].inflight and now - self.states[key].last_poll >=
                   min(900, POLL_SECONDS * 2 ** min(self.states[key].failures, 4))]
            return min(due, key=lambda key: self.states[key].last_poll) if due else None

    def observe(self, key, signature, quiet, now):
        state = self.states[key]
        state.last_poll = now
        recovered = state.failed
        state.failed = False
        state.failures = 0
        if state.baseline is None:
            state.baseline = signature
        if signature == state.baseline:
            state.candidate = state.changed_at = None
            return False, recovered
        if signature != state.candidate:
            state.candidate, state.changed_at = signature, now
        ready = now - state.changed_at >= quiet
        return ready, recovered

    def failed(self, key, now):
        state = self.states[key]
        first = not state.failed
        state.last_poll, state.failed = now, True
        state.failures += 1
        state.candidate = state.changed_at = None
        return first

    def acknowledge(self, key):
        with self.lock:
            state = self.states[key]
            if state.candidate is not None:
                state.baseline = state.candidate
                state.candidate = state.changed_at = None

    def begin(self, key):
        with self.lock:
            state = self.states[key]
            state.inflight = True
            return state

    def finish(self, key, state, success):
        with self.lock:
            if self.states.get(key) is not state:
                return
            state.inflight = False
            if success:
                self.acknowledge(key)
