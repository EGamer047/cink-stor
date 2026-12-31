"""Temporary, disk-backed membership index for large mirror scans."""
import sqlite3
import tempfile
from pathlib import Path


class PathIndex:
    """Keep the SQLite page cache bounded and discard the index on close."""
    def __init__(self):
        self.directory = tempfile.TemporaryDirectory(prefix="cink-index-")
        self.db = None
        try:
            self.db = sqlite3.connect(str(Path(self.directory.name) / "paths.sqlite3"))
            self.db.execute("PRAGMA cache_size = -2048")
            self.db.execute("PRAGMA temp_store = FILE")
            # The index is disposable and is never used for recovery.
            self.db.execute("PRAGMA journal_mode = OFF")
            self.db.execute("CREATE TABLE paths (path TEXT PRIMARY KEY) WITHOUT ROWID")
        except Exception:
            self.close()
            raise

    def add(self, path):
        self.db.execute("INSERT OR IGNORE INTO paths VALUES (?)", (path,))

    def add_unique(self, path):
        return self.db.execute("INSERT OR IGNORE INTO paths VALUES (?)", (path,)).rowcount == 1

    def __contains__(self, path):
        return self.db.execute("SELECT 1 FROM paths WHERE path = ?", (path,)).fetchone() is not None

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = None
        self.directory.cleanup()
