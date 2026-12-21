"""All tests use disposable synthetic workspaces and in-process principals."""

import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException

from app import agents, rooms, settings, workspaces  # Register operations
from app.actions import execute
from app.store import Database, Context

OWNER = "owner@example.invalid"
OTHER = "member@example.invalid"
ADMIN = "admin@example.invalid"


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "workspace.sqlite"
        self.store = Database(self.path)
        self.config = dict(models=["Local tools"])
        with self.store.connect(True) as db:
            for actor in (OWNER, OTHER, ADMIN):
                workspaces.introduce(db, actor)
            self.wid = workspaces.create_workspace(db, OWNER, "Studio")
        self.lead = self.items("agent")[0]
        self.main = self.items("thread")[0]

    @contextmanager
    def open(self, actor=OWNER, wid=None):
        with self.store.connect(True) as db:
            yield Context(db, wid or self.wid, actor, self.config)

    def act(self, op, actor=OWNER, **data):
        with self.open(actor) as ctx:
            return execute(ctx, op, data)

    def items(self, kind, actor=OWNER):
        with self.open(actor) as ctx:
            return ctx.all(kind)

    def get(self, item, actor=OWNER):
        with self.open(actor) as ctx:
            return ctx.get(item["id"] if isinstance(item, dict) else item)

    @contextmanager
    def denied(self, code=403):
        with self.assertRaises(HTTPException) as error:
            yield
        self.assertEqual(error.exception.status_code, code, error.exception.detail)

    def join(self, actor=OTHER, role="member"):
        self.act("people.invite", address=actor, role=role)
        with self.store.connect(True) as db:
            workspaces.answer_invite(db, actor, self.wid, True)

    def hire(self, name="Specialist", **props):
        return self.act("agent.hire", name=name, purpose="Review local notes.", **props)


def rev(record):
    return dict(id=record["id"], version=record["version"])
