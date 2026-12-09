"""SQLite connection, tables and transactions."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Callable

from .models import DEFAULT_CATEGORIES

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    manager_id INTEGER REFERENCES users(id),
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY,
    submission_key TEXT NOT NULL UNIQUE,
    employee_id INTEGER NOT NULL REFERENCES users(id),
    approver_id INTEGER NOT NULL REFERENCES users(id),
    agent_id INTEGER REFERENCES users(id),
    category_id INTEGER NOT NULL REFERENCES categories(id),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    transcript TEXT NOT NULL,
    seat TEXT NOT NULL,
    priority TEXT NOT NULL,
    approval TEXT NOT NULL,
    work TEXT NOT NULL,
    rejection_reason TEXT,
    created_at TEXT NOT NULL,
    waiting_since TEXT,
    resolved_at TEXT
);
CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY,
    complaint_id INTEGER NOT NULL REFERENCES complaints(id),
    author_id INTEGER NOT NULL REFERENCES users(id),
    text TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY,
    complaint_id INTEGER NOT NULL REFERENCES complaints(id),
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    message TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reminders (
    complaint_id INTEGER NOT NULL REFERENCES complaints(id),
    kind TEXT NOT NULL,
    sent_at TEXT NOT NULL,
    PRIMARY KEY (complaint_id, kind)
);
-- History can be added to, but never changed.
CREATE TRIGGER IF NOT EXISTS history_no_update BEFORE UPDATE ON history
BEGIN SELECT RAISE(ABORT, 'History cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS history_no_delete BEFORE DELETE ON history
BEGIN SELECT RAISE(ABORT, 'History cannot be deleted'); END;
"""


class Database:
    def __init__(self, path: Path | str):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path), isolation_level=None, timeout=10)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        self._depth = 0
        self._after_commit: list[Callable[[], None]] = []
        if not self.one("SELECT 1 FROM categories"):
            for name in DEFAULT_CATEGORIES:
                self.run("INSERT OR IGNORE INTO categories (name) VALUES (?)", name)

    def run(self, sql: str, *params) -> sqlite3.Cursor:
        return self._conn.execute(sql, params)

    def one(self, sql: str, *params) -> sqlite3.Row | None:
        return self.run(sql, *params).fetchone()

    def all(self, sql: str, *params) -> list[sqlite3.Row]:
        return self.run(sql, *params).fetchall()

    @contextmanager
    def transaction(self):
        """All-or-nothing block. Locks out other writers, so checks made inside stay true."""
        if self._depth == 0:
            self._conn.execute("BEGIN IMMEDIATE")
        self._depth += 1
        try:
            yield
        except BaseException:
            self._depth -= 1
            if self._depth == 0:
                self._conn.execute("ROLLBACK")
                self._after_commit.clear()
            raise
        self._depth -= 1
        if self._depth == 0:
            self._conn.execute("COMMIT")
            pending, self._after_commit = self._after_commit, []
            for action in pending:
                action()

    def after_commit(self, action: Callable[[], None]) -> None:
        """Run something slow or irreversible (such as email) only once the data is saved."""
        if self._depth:
            self._after_commit.append(action)
        else:
            action()

    def close(self) -> None:
        self._conn.close()
