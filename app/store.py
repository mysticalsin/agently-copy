"""Transactional SQLite store and the single read boundary for a workspace."""

import fcntl
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parent


def now():
    return time.time_ns() // 1_000_000


def uid():
    return uuid.uuid4().hex


def require(condition, message="You don’t have access to this item.", status=403):
    if not condition:
        raise HTTPException(status, message)


def valid(condition, message):
    require(condition, message, 422)


def stale():
    raise HTTPException(409, "This changed in another window. Reopen it before saving.")


def versioned(record, version):
    if record["version"] != version:
        stale()


def unpack(row):
    if row is None:
        return None
    obj = dict(row)
    data = json.loads(obj.pop("data"))
    return {**data, **obj}


class ClosedAccount(HTTPException):
    """This running instance belongs to an identity that no longer exists."""

    def __init__(self):
        super().__init__(410, "This local account was deleted. Its session has ended.")


class SignedOut(ClosedAccount):
    def __init__(self):
        HTTPException.__init__(self, 410, "This local server has been signed out.",
                               headers={"X-Session-Ended": "signed-out"})


class Database:
    def __init__(self, path):
        self.identity = None
        self.client_id = None
        self.next_contact = 0
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        # Serialize the version check with upgrades across local app instances.
        # A per-script BEGIN alone leaves both instances seeing the old number.
        with open(f"{self.path}.migrate", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not self.path.exists():
                self.path.touch(mode=0o600, exist_ok=False)
            self.path.chmod(0o600)
            self._migrate()

    def _migrate(self):
        scripts = sorted((ROOT / "migrations").glob("*.sql"))
        if not scripts or any(not script.name.startswith(f"{i:03}_")
                              for i, script in enumerate(scripts, 1)):
            raise RuntimeError("Database migrations must be numbered consecutively from 001.")
        with self.connect() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > len(scripts):
                raise RuntimeError("The database is newer than this application.")
            db.execute("PRAGMA journal_mode=WAL")
            for index, script in enumerate(scripts[version:], version + 1):
                db.executescript(f"BEGIN IMMEDIATE;\n{script.read_text()}\n"
                                 f"PRAGMA user_version={index};\nCOMMIT;")

    @contextmanager
    def connect(self, write=None):
        db = sqlite3.connect(self.path, timeout=8, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            if write is not None:
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            if self.identity and not db.execute(
                "SELECT 1 FROM accounts WHERE address=? AND instance=?", self.identity
            ).fetchone():
                raise ClosedAccount()
            if self.client_id is not None and not db.execute(
                "SELECT 1 FROM local_sessions WHERE id=? AND account=? AND ended=0",
                (self.client_id, self.identity[0]),
            ).fetchone():
                raise SignedOut()
            yield db
            if write:
                from .org import record
                record(db)
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()


ENVELOPE = {"id", "workspace", "kind", "owner", "scope", "created", "updated", "version"}


def payload(entry):
    return json.dumps({k: v for k, v in entry.items() if k not in ENVELOPE}, ensure_ascii=False)


class Context:
    """One authenticated member, one transaction. Share reads never imply write rights."""

    def __init__(self, db, workspace, actor, config=None):
        self.db, self.wid, self.actor = db, workspace, actor
        self.config = config or {}
        row = self.one("SELECT w.*,m.role,m.prefs FROM workspaces w JOIN members m "
                       "ON m.workspace=w.id WHERE w.id=? AND m.address=?", workspace, actor)
        require(row, "This workspace isn’t available.", 404)
        self.role = row["role"]
        self.admin = self.role in ("owner", "admin")
        self.options = json.loads(row["options"])
        self.prefs = json.loads(row["prefs"])
        self.name = row["name"]
        self.revision = row["revision"]

    def one(self, sql, *params):
        return self.db.execute(sql, params).fetchone()

    def many(self, sql, *params):
        return [dict(row) for row in self.db.execute(sql, params)]

    def member(self, address):
        return self.one("SELECT address,role,manager FROM members WHERE workspace=? AND address=?",
                        self.wid, address)

    def touch(self):
        self.db.execute("UPDATE workspaces SET revision=revision+1 WHERE id=?", (self.wid,))

    def _load(self, key):
        return unpack(self.one("SELECT * FROM entries WHERE workspace=? AND id=?", self.wid, key))

    def visible(self, obj):
        if not obj or obj["workspace"] != self.wid:
            return False
        if obj["kind"] == "room":
            return obj["owner"] == self.actor or self.actor in obj["members"]
        if obj["scope"] == "room":
            room = self._load(obj["room"])
            return bool(room and room["kind"] == "room" and self.visible(room))
        return obj["scope"] == "workspace" or obj["owner"] == self.actor

    def get(self, key, kind=None, *, own=False, version=None):
        obj = self._load(key)
        require(self.visible(obj) and (not kind or obj["kind"] == kind),
                "This item isn’t available.", 404)
        if own:
            require(obj["owner"] == self.actor)
        if version is not None:
            versioned(obj, version)
        return obj

    def all(self, kind=None):
        query = "SELECT * FROM entries WHERE workspace=?"
        params = [self.wid]
        if kind:
            query += " AND kind=?"
            params.append(kind)
        records = self.db.execute(query + " ORDER BY rowid", params)
        return [obj for obj in map(unpack, records) if self.visible(obj)]

    def create(self, kind, data, scope="private"):
        assert not ENVELOPE.intersection(data)
        if scope == "room":
            self.get(data["room"], "room")
        key, t = uid(), now()
        self.db.execute("INSERT INTO entries VALUES (?,?,?,?,?,?,?,?,1)",
                        (key, self.wid, kind, self.actor, scope, payload(data), t, t))
        self.touch()
        return self.get(key)

    def save(self, obj, *, history=False):
        # Caller checks operation-specific permission and expected client revision.
        before = self.get(obj["id"], obj["kind"], version=obj["version"])
        if history:
            self.db.execute("INSERT INTO revisions VALUES(?,?,?,?,?)",
                            (obj["id"], obj["version"], now(), self.actor, payload(before)))
        t = now()
        self.db.execute("UPDATE entries SET data=?,scope=?,updated=?,version=version+1 "
                        "WHERE workspace=? AND id=?",
                        (payload(obj), obj["scope"], t, self.wid, obj["id"]))
        self.touch()
        obj.update(updated=t, version=obj["version"] + 1)
        return obj

    def remove(self, obj):
        self.get(obj["id"], obj["kind"], version=obj["version"])
        self.db.execute("DELETE FROM entries WHERE workspace=? AND id=?", (self.wid, obj["id"]))
        self.touch()
