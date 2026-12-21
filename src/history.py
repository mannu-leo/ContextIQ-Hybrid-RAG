"""Local opt-in history. Each connection stays on the calling thread."""

import sqlite3
import json
from contextlib import closing


class History:
    def __init__(self, path):
        self.path = path
        self.run("""CREATE TABLE IF NOT EXISTS searches
                    (id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
                     mode TEXT, ms REAL, cached INTEGER, result TEXT)""")

    def run(self, sql, params=()):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            return conn.execute(sql, params).fetchall()

    def save(self, item):
        self.run(
            "INSERT INTO searches(mode,ms,cached,result) VALUES(?,?,?,?)",
            (item["mode"], item["ms"], item["cached"], json.dumps(item)),
        )
        self.run(
            "DELETE FROM searches WHERE id NOT IN (SELECT id FROM searches ORDER BY id DESC LIMIT 50)"
        )

    def recent(self):
        return [
            (ts, json.loads(data))
            for ts, data in self.run(
                "SELECT created,result FROM searches ORDER BY id DESC"
            )
        ]

    def clear(self):
        self.run("DELETE FROM searches")
