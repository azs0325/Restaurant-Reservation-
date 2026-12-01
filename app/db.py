"""Read-only connections to the generated restaurant database."""

import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "database" / "app.db"
BUILD_COMMAND = 'sqlite3 -bail :memory: ".read database/build.sql"'
QUERY_SECONDS = 5


def connect():
    """Open the generated file without creating or modifying it."""
    conn = sqlite3.connect(DB_PATH.as_uri() + "?mode=ro", uri=True, timeout=QUERY_SECONDS)
    deadline = time.monotonic() + QUERY_SECONDS
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10000)
    return conn
