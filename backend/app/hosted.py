"""Single-process live demo. Each browser tab gets a private, temporary SQLite file."""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic

from fastapi import HTTPException
from fastapi.staticfiles import StaticFiles

from app.db import Database
from app.main import create_app


@dataclass
class Session:
    folder: TemporaryDirectory
    database: Database
    touched: float
    active: int = 0
    writes: int = 0


class Sessions:
    def __init__(self, capacity=100, ttl=1800):
        self.capacity = capacity
        self.ttl = ttl
        self.sessions: dict[str, Session] = {}
        self.lock = Lock()

    @contextmanager
    def acquire(self, key, writing):
        if not re.fullmatch(r"[0-9a-f]{32}", key):
            raise HTTPException(400, "Reload the demo to start a session.")
        with self.lock:
            now = monotonic()
            for old, entry in list(self.sessions.items()):
                if not entry.active and now - entry.touched > self.ttl:
                    entry.folder.cleanup()
                    del self.sessions[old]
            if key not in self.sessions:
                if len(self.sessions) >= self.capacity:
                    raise HTTPException(503, "The demo is busy. Please try again later.")
                directory = TemporaryDirectory(prefix="schedule-")
                database = Database(Path(directory.name) / "schedule.db")
                database.seed_if_empty()
                self.sessions[key] = Session(directory, database, now)
            entry = self.sessions[key]
            if writing:
                if entry.writes >= 60:
                    raise HTTPException(429, "Session limit reached. Open a new tab to start again.")
                entry.writes += 1
            entry.active += 1
        try:
            yield entry.database
        finally:
            with self.lock:
                entry.active -= 1
                entry.touched = monotonic()


def hosted(web_dir=None):
    service = create_app(sessions=Sessions())
    if web_dir:
        service.mount("/", StaticFiles(directory=web_dir, html=True))
    return service
