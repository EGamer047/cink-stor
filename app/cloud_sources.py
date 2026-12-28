"""Cloud connections backed by a restricted rclone configuration.

Only provider-specific settings are accepted. The transient config is private,
never passed on the command line as a credential, and removed on close.
"""
import configparser
from contextlib import contextmanager
from collections import OrderedDict, deque
import hashlib
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import weakref
from datetime import datetime
from pathlib import Path

from .security import component, validate_path

PROVIDERS = {"gdrive": "drive", "onedrive": "onedrive", "mega": "mega", "s3": "s3"}
FIELDS = {
    "gdrive": {"token", "client_id", "client_secret", "root_folder_id", "resource_key"},
    "onedrive": {"token", "client_id", "client_secret", "drive_id", "drive_type", "root_folder_id"},
    "mega": {"user", "pass"},
    "s3": {"provider", "access_key_id", "secret_access_key", "region", "endpoint", "session_token", "anonymous"},
}
REQUIRED = {"gdrive": {"token"}, "onedrive": {"token", "drive_id", "drive_type"},
            "mega": {"user", "pass"}, "s3": {"provider", "access_key_id", "secret_access_key"}}
_locks = weakref.WeakValueDictionary()
_locks_guard = threading.Lock()
_refreshes = OrderedDict()


def fingerprint(value):
    return hashlib.sha256(value.encode()).digest()


def record_refresh(key, previous, current):
    # Called while holding the connection lock. Retain hashes only.
    history = _refreshes.setdefault(key, deque(maxlen=32))
    history.append((fingerprint(previous), fingerprint(current)))
    _refreshes.move_to_end(key)
    while len(_refreshes) > 1024:
        _refreshes.popitem(last=False)


def is_refresh(key, previous, current):
    value = fingerprint(previous)
    for before, after in _refreshes.get(key, ()):
        if before == value:
            value = after
    return value == fingerprint(current)


def connection_lock(key):
    with _locks_guard:
        lock = _locks.get(key)
        if lock is None:
            lock = threading.Lock()
            _locks[key] = lock
        return lock


def process_blocks(cmd, env, idle_timeout=120):
    """Stream bounded blocks, terminating the child on timeout or consumer cancellation."""
    with subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        blocks, stop = queue.Queue(maxsize=2), threading.Event()
        def enqueue(value):
            while not stop.is_set():
                try:
                    blocks.put(value, timeout=.1)
                    return
                except queue.Full:
                    pass
        def read():
            try:
                while not stop.is_set() and (block := proc.stdout.read1(65536)):
                    enqueue(block)
            finally:
                enqueue(None)
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        try:
            while True:
                try:
                    block = blocks.get(timeout=idle_timeout)
                except queue.Empty:
                    raise ValueError("Cloud operation timed out.") from None
                if block is None:
                    break
                yield block
            if proc.wait(timeout=10):
                raise ValueError("Cloud operation failed. Check credentials and permissions.")
        finally:
            stop.set()
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            reader.join(timeout=2)


def normalize_s3_config(values):
    """Accept AWS CLI/SDK credential JSON and normalize to restricted rclone keys."""
    if not isinstance(values, dict):
        return values
    aliases = {"AccessKeyId": "access_key_id", "SecretAccessKey": "secret_access_key",
               "SessionToken": "session_token", "aws_access_key_id": "access_key_id",
               "aws_secret_access_key": "secret_access_key", "aws_session_token": "session_token"}
    values = dict(values)
    if "Credentials" in values:
        credentials = values.pop("Credentials")
        if values or not isinstance(credentials, dict):
            raise ValueError("Use a Credentials object or flat S3 fields.")
        values = dict(credentials)
    # AWS STS adds an expiration timestamp to temporary credentials.
    if "Expiration" in values:
        values.pop("Expiration")
    normalized = {}
    for key, value in values.items():
        key = aliases.get(key, key)
        if key in normalized:
            raise ValueError("Remove duplicate S3 credential fields.")
        normalized[key] = value
    if any(key in values for key in aliases):
        normalized.setdefault("provider", "AWS")
    return normalized


def parse_config(protocol, raw):
    """Parse a JSON object of rclone settings without allowing arbitrary options."""
    try:
        values = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        raise ValueError("Enter a valid JSON object for cloud configuration.") from None
    if protocol == "s3":
        values = normalize_s3_config(values)
    try:
        if not isinstance(values, dict):
            raise ValueError()
        required = REQUIRED[protocol]
        if protocol == "s3" and not required <= values.keys() and values.get("anonymous") != "true":
            raise ValueError()
        if protocol == "s3" and values.get("anonymous") == "true":
            required = {"provider"}
            if {"access_key_id", "secret_access_key", "session_token"} & values.keys():
                raise ValueError()
        elif protocol == "s3" and "anonymous" in values:
            raise ValueError()
        if (not required <= values.keys()
                or not values.keys() <= FIELDS[protocol]
                or any(not isinstance(v, str) or not v or len(v) > 16384 or "\n" in v or "\r" in v or "\x00" in v
                       for v in values.values())):
            raise ValueError()
        if protocol in ("gdrive", "onedrive") and not isinstance(json.loads(values["token"]), dict):
            raise ValueError()
        if protocol == "onedrive" and values["drive_type"] not in ("personal", "business", "documentLibrary"):
            raise ValueError()
        if protocol == "s3" and values.get("endpoint"):
            from urllib.parse import urlsplit
            url = urlsplit(values["endpoint"])
            if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
                raise ValueError()
        return values
    except (ValueError, TypeError, KeyError):
        if protocol == "s3":
            raise ValueError("Invalid S3 configuration. Provide provider, access_key_id and secret_access_key, or provider and anonymous: \"true\". Optional fields are region, endpoint (HTTPS) and session_token. AWS credential JSON is also supported.") from None
        raise ValueError("Invalid cloud configuration. Check the provider fields in the setup guide.") from None


def is_writable(protocol, raw_config):
    if protocol not in PROVIDERS:
        return False
    try:
        return parse_config(protocol, raw_config).get("anonymous") != "true"
    except ValueError:
        return False


class CloudSource:
    def __init__(self, connection, save_config=None, load_config=None):
        self.c = connection
        self.base = connection["path"].strip("/")
        self.save_config = save_config
        self.load_config = load_config
        self.current_password = connection["password"]
        self.temp = None
        self.config = None

    def open(self):
        if self.temp is not None:
            return
        values = parse_config(self.c["protocol"], self.c["password"])
        if not shutil.which("rclone"):
            raise ValueError("Cloud sources require rclone on the server PATH.")
        self.temp = tempfile.TemporaryDirectory(prefix="cink-cloud-")
        self.config = Path(self.temp.name) / "rclone.conf"
        try:
            self.write_config(values)
        except BaseException:
            self.close()
            raise

    def write_config(self, values):
        parser = configparser.RawConfigParser()
        values = {k: v for k, v in values.items() if k != "anonymous"}
        parser["cink"] = {"type": PROVIDERS[self.c["protocol"]], **values}
        fd = os.open(self.config, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf8") as output:
            parser.write(output)

    @contextmanager
    def session(self):
        # rclone can rotate refresh tokens. Serialize commands for the same saved
        # connection and reload the latest encrypted value before each command.
        lock = connection_lock(self.c["id"]) if self.c.get("id") else threading.Lock()
        with lock:
            if self.load_config and self.c.get("id"):
                latest = self.load_config(self.c["id"], self.c["protocol"])
                if latest != self.current_password:
                    if not is_refresh(self.c["id"], self.current_password, latest):
                        raise ValueError("Cloud connection changed during operation. Retry with the updated connection.")
                    self.write_config(parse_config(self.c["protocol"], latest))
                    self.current_password = latest
            try:
                yield
            finally:
                self.persist_config()

    def persist_config(self):
        if self.c["protocol"] not in ("gdrive", "onedrive") or not self.save_config or not self.config or not self.config.exists():
            return
        parser = configparser.RawConfigParser()
        parser.read(self.config, encoding="utf8")
        values = dict(parser["cink"])
        values.pop("type", None)
        raw = json.dumps(values)
        parse_config(self.c["protocol"], raw)
        if values != parse_config(self.c["protocol"], self.current_password):
            self.save_config(dict(self.c, password=self.current_password), raw)
            if self.c.get("id"):
                record_refresh(self.c["id"], self.current_password, raw)
            self.current_password = raw

    def command(self, *args):
        if not self.config:
            raise ValueError("Cloud connection is closed.")
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("RCLONE_", "AWS_"))}
        env["AWS_EC2_METADATA_DISABLED"] = "true"
        return ["rclone", "--config", str(self.config), "--log-level", "ERROR", *args], env

    def path(self, relative):
        validate_path(relative, remote=False)
        return "cink:" + "/".join(filter(None, (self.base, relative.strip("/"))))

    def require_write(self):
        values = parse_config(self.c["protocol"], self.current_password)
        if values.get("anonymous") == "true":
            raise ValueError("Anonymous cloud connections cannot write.")

    def mutate(self, *args):
        """Run a bounded command without exposing its configuration or diagnostics."""
        self.require_write()
        cmd, env = self.command(*args)
        with self.session():
            # Server-side copies may run for minutes without writing stdout.
            for _ in process_blocks(cmd, env, idle_timeout=3600):
                pass

    def upload(self, path, stream, size):
        """Stream only to a unique staging name supplied by the sync engine."""
        self.require_write()
        cmd, env = self.command("rcat", "--size", str(size), "--", self.path(path))
        with self.session(), subprocess.Popen(cmd, env=env, stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
            errors = []
            finished = threading.Event()

            def feed():
                try:
                    while block := stream.read(65536):
                        proc.stdin.write(block)
                    proc.stdin.close()
                except BaseException as exc:
                    errors.append(exc)
                    proc.kill()
                finally:
                    finished.set()

            feeder = threading.Thread(target=feed, daemon=True)
            feeder.start()
            try:
                while not finished.wait(.25):
                    cancel = getattr(stream, "cancel", None)
                    if cancel is not None and cancel.is_set():
                        raise InterruptedError("Transfer cancelled")
                    if proc.poll() is not None:
                        break
                if errors:
                    raise errors[0]
                if proc.wait(timeout=180) != 0:
                    raise ValueError("Cloud upload failed. Check write permissions.")
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
                feeder.join(timeout=2)

    def content_hash(self, path):
        from hashlib import sha256
        digest = sha256()
        class Sink:
            def write(self, block):
                digest.update(block)
        self.download_from(path, Sink())
        return digest.digest()

    def move_new(self, source, destination):
        """Copy and verify before removing the original. Never request an overwrite."""
        self.require_write()
        parent, _, name = destination.rpartition("/")
        if any(row[0] == name for row in self.list(parent)):
            raise ValueError("Cloud destination already exists.")
        original = self.content_hash(source)
        self.mutate("copyto", "--immutable", "--", self.path(source), self.path(destination))
        if self.content_hash(destination) != original or self.content_hash(source) != original:
            raise ValueError("Cloud copy changed during publication. Both copies were retained.")
        self.mutate("deletefile", "--", self.path(source))

    def list(self, path, timeout=None):
        limits = ("--timeout", f"{timeout}s", "--contimeout", f"{min(timeout, 10)}s") if timeout else ()
        cmd, env = self.command("lsjson", "--max-depth", "1", *limits, "--", self.path(path))
        try:
            with self.session():
                data = bytearray()
                for block in process_blocks(cmd, env, idle_timeout=timeout or 120):
                    data.extend(block)
                    if len(data) > 16 * 1024 * 1024:
                        raise ValueError("Cloud folder listing exceeds the 16 MiB limit. Select a smaller folder.")
            rows = json.loads(data)
            entries, names = [], set()
            for row in rows:
                name = component(row["Name"])
                if name in names:
                    raise ValueError("Cloud folder contains duplicate names. Choose a unique folder.")
                names.add(name)
                modified = row.get("ModTime")
                stamp = datetime.fromisoformat(modified.replace("Z", "+00:00")).timestamp() if modified else None
                entries.append((name, bool(row["IsDir"]), row.get("Size"), stamp))
            return entries
        except (subprocess.SubprocessError, OSError, KeyError, TypeError, json.JSONDecodeError):
            raise ValueError("Cloud folder listing failed. Check credentials, permissions and rclone setup.") from None

    def download(self, path, dst):
        self.download_from(path, dst)

    def download_from(self, path, dst, offset=0):
        cmd, env = self.command("cat", "--offset", str(offset), "--", self.path(path))
        with self.session():
            for block in process_blocks(cmd, env):
                dst.write(block)

    def read_sample(self, path):
        cmd, env = self.command("cat", "--count", "1", "--", self.path(path))
        try:
            with self.session():
                return b"".join(process_blocks(cmd, env))[:1]
        except (OSError, subprocess.SubprocessError):
            raise ValueError("Cloud file read failed.") from None

    def close(self):
        if self.temp is None:
            return
        self.temp.cleanup()
        self.temp = self.config = None
