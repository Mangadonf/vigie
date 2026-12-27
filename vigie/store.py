"""Journal SQLite scellé : chaque ligne porte l'empreinte de la précédente."""
import hashlib
import json
import os
import sqlite3
import time


class Store:
    def __init__(self, path):
        if path != ":memory:":
            os.makedirs(os.path.dirname(path) or ".", mode=0o700, exist_ok=True)
            os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript(
            "CREATE TABLE IF NOT EXISTS journal(id INTEGER PRIMARY KEY, at REAL NOT NULL, record TEXT NOT NULL, seal TEXT NOT NULL);"
            "CREATE INDEX IF NOT EXISTS journal_at ON journal(at);"
            "CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);"
            "CREATE TABLE IF NOT EXISTS chrono(id INTEGER PRIMARY KEY, at REAL NOT NULL, label TEXT NOT NULL, seconds REAL NOT NULL);")
        row = self.db.execute("SELECT seal FROM journal ORDER BY id DESC LIMIT 1").fetchone()
        self.last = row[0] if row else ""

    @staticmethod
    def _seal(previous, at, record):
        return hashlib.sha256(("%s|%r|%s" % (previous, at, record)).encode()).hexdigest()

    def add(self, **record):
        at, text = time.time(), json.dumps(record, ensure_ascii=False, sort_keys=True)
        seal = self._seal(self.last, at, text)
        with self.db:
            row = self.db.execute("INSERT INTO journal(at, record, seal) VALUES(?,?,?)", (at, text, seal)).lastrowid
        self.last = seal
        return dict(record, id=row, at=at)

    def rows(self, where="1", args=(), limit=-1, descending=False):
        sql = "SELECT id, at, record FROM journal WHERE %s ORDER BY id %s LIMIT ?" % (where, "DESC" if descending else "ASC")
        return [dict(json.loads(r), id=i, at=at) for i, at, r in self.db.execute(sql, (*args, limit))]

    def verify(self):
        """Rend l'id de la première ligne altérée, ou None."""
        previous = ""
        for i, at, record, seal in self.db.execute("SELECT id, at, record, seal FROM journal ORDER BY id"):
            if seal != self._seal(previous, at, record):
                return i
            previous = seal
        return None

    def get(self, key, default=None):
        row = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, key, value):
        with self.db:
            self.db.execute("INSERT INTO meta VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))

    def delete(self, key):
        with self.db:
            self.db.execute("DELETE FROM meta WHERE key=?", (key,))

    def add_chrono(self, label, seconds):
        with self.db:
            self.db.execute("INSERT INTO chrono(at, label, seconds) VALUES(?,?,?)", (time.time(), label, seconds))

    def chronos(self):
        return [dict(at=a, label=l, seconds=s) for a, l, s in self.db.execute("SELECT at, label, seconds FROM chrono ORDER BY id DESC LIMIT 8")]
