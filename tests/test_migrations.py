"""Upgrade and recover temporary on-disk stores without the web layer."""

import json
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from app.store import Database, ROOT


class Migrations(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "project.sqlite"
        self.scripts = sorted((ROOT / "migrations").glob("*.sql"))

    def assert_ready(self, store):
        with store.connect(False) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], len(self.scripts))
            self.assertEqual(db.execute("PRAGMA quick_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_concurrent_first_open_and_restart(self):
        barrier = threading.Barrier(12)

        def boot(_):
            barrier.wait(timeout=10)
            self.assert_ready(Database(self.path))

        with ThreadPoolExecutor(max_workers=12) as pool:
            for attempt in range(2):
                list(pool.map(boot, range(12)))

    def test_failed_upgrade_rolls_back_and_can_be_resumed(self):
        migration_dir = self.root / "migrations"
        migration_dir.mkdir()
        for script in self.scripts:
            (migration_dir / script.name).write_text(script.read_text())
        extra = migration_dir / f"{len(self.scripts) + 1:03}_invalid.sql"
        extra.write_text("CREATE TABLE temporary_change(x INT); SELECT * FROM missing;")
        with patch("app.store.ROOT", self.root):
            with self.assertRaisesRegex(sqlite3.OperationalError, "missing"):
                Database(self.path)
        store = Database(self.path)
        self.assert_ready(store)
        with store.connect(False) as db:
            self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name='temporary_change'").fetchall())

    def test_v1_upgrade_preserves_work_and_backfills_without_duplicates(self):
        db = sqlite3.connect(self.path)
        with db:
            db.executescript(self.scripts[0].read_text())
            db.execute("PRAGMA user_version=1")
            db.execute("INSERT INTO accounts(address,name) VALUES('a','Operator')")
            db.execute("INSERT INTO workspaces(id,name,created) VALUES('w','Studio',1)")
            db.execute("INSERT INTO members(workspace,address,role) VALUES('w','a','owner')")
            db.executemany("INSERT INTO entries VALUES(?,'w','skill','a','workspace','{}',1,2,1)",
                           [(str(i),) for i in range(27)])
            for key, payload in [("review", dict(status="waiting", wait="approval", schedule="daily")),
                                 ("chat", dict(status="waiting", wait="question"))]:
                db.execute("INSERT INTO entries VALUES(?,'w','job','a','private',?,7,100,1)",
                           (key, json.dumps(payload)))
        db.close()
        for attempt in range(2):
            store = Database(self.path)
            self.assert_ready(store)
            with store.connect(False) as db:
                rows = db.execute("SELECT data FROM entries WHERE kind='activation' ORDER BY rowid")
                self.assertEqual([json.loads(r[0])["key"] for r in rows], [str(i) for i in range(25)])
                review, chat = db.execute("SELECT * FROM entries WHERE kind='job' ORDER BY rowid")
                self.assertEqual(json.loads(review["data"])["askUntil"], 604800100)
                self.assertEqual(review["version"], 2)
                self.assertNotIn("askUntil", json.loads(chat["data"]))
                self.assertEqual(chat["version"], 1)

    def test_future_version_is_never_downgraded(self):
        with Database(self.path).connect() as db:
            db.execute("PRAGMA user_version=5000")
        with self.assertRaisesRegex(RuntimeError, "newer"):
            Database(self.path)
        db = sqlite3.connect(self.path)
        self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 5000)
        db.close()
