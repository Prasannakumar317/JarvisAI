from contextlib import contextmanager
from pathlib import Path
import json
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS permission (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS memory (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS conversation (
    id INTEGER PRIMARY KEY, ts REAL NOT NULL, role TEXT NOT NULL, text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL, result TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS metrics (
    ts REAL PRIMARY KEY, cpu REAL, ram REAL, disk REAL, battery REAL
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY, ts REAL NOT NULL, text TEXT NOT NULL, read INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL,
    due REAL, done INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS workflows (
    key TEXT PRIMARY KEY, value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS workflow_runs (
    id INTEGER PRIMARY KEY, ts REAL NOT NULL, name TEXT NOT NULL, result TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS tasks_due ON tasks(done, due);
CREATE INDEX IF NOT EXISTS activity_ts ON activity(ts);
CREATE INDEX IF NOT EXISTS notifications_ts ON notifications(ts);
CREATE INDEX IF NOT EXISTS conversation_ts ON conversation(ts);
CREATE INDEX IF NOT EXISTS workflow_runs_ts ON workflow_runs(ts);
"""


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > 1:
                raise RuntimeError("This database requires a newer Jarvis version.")
            db.execute("PRAGMA journal_mode=WAL")
            if version == 0:
                db.executescript("BEGIN;\n" + SCHEMA + "\nPRAGMA user_version=1;\nCOMMIT;")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def rows(self, sql, args=()):
        with self.connect() as db:
            return [dict(row) for row in db.execute(sql, args)]

    def write(self, sql, args=()):
        with self.connect() as db:
            return db.execute(sql, args).lastrowid

    def kv(self, table):
        if table not in {"settings", "permission", "memory", "workflows"}:
            raise ValueError("Unknown preference store.")
        return {row["key"]: json.loads(row["value"]) for row in self.rows(f"SELECT * FROM {table}")}

    def set(self, table, key, value):
        if table not in {"settings", "permission", "memory", "workflows"}:
            raise ValueError("Unknown preference store.")
        if value is None:
            self.write(f"DELETE FROM {table} WHERE key=?", (key,))
        else:
            self.write(f"INSERT INTO {table} VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                       (key, json.dumps(value, ensure_ascii=False)))

    def log(self, name, result):
        self.write("INSERT INTO activity(ts,name,result) VALUES (?,?,?)", (time.time(), name, result))

    def notify(self, message):
        self.write("INSERT INTO notifications(ts,text) VALUES (?,?)", (time.time(), message))

    def prune(self, days):
        cutoff = time.time() - min(max(days, 1), 3650) * 86400
        with self.connect() as db:
            for table in ("metrics", "activity", "conversation", "notifications", "workflow_runs"):
                db.execute(f"DELETE FROM {table} WHERE ts < ?", (cutoff,))

    def backup(self, target: Path):
        if target.exists():
            raise FileExistsError("Choose an unused backup filename.")
        with self.connect() as source:
            destination = sqlite3.connect(target)
            try:
                source.backup(destination)
            finally:
                destination.close()
