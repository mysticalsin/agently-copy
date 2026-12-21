"""Account retirement must never turn a private object into inherited work."""

import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import account_removal, workspaces
from app.server import app_for
from app.store import ClosedAccount
from tests.base import ADMIN, OTHER, OWNER, Case, rev


class Removal(Case):
    def client(self, actor):
        return self.enterContext(TestClient(app_for(self.path, actor, background=False),
                                            base_url="http://127.0.0.1", headers={"x-agently": "local"}))

    def preview(self, client):
        return client.get("/api/account/removal").raise_for_status().json()

    def retire(self, client, address, *, code=200, review=None):
        previous = self.preview(client) if review is None else review
        result = client.post("/api/account/removal", json=dict(email=address, review=previous))
        self.assertEqual(result.status_code, code, result.text[:240])
        if code == 200:
            self.assertEqual(result.json(), dict(deleted=True))

    def test_wrong_address_stale_preview_and_ownership_block_without_side_effects(self):
        me = self.client(OWNER)
        first = self.preview(me)
        self.retire(me, OTHER, code=422)
        self.join()
        self.retire(me, OWNER, review=first, code=409)
        blocked = self.preview(me)
        self.assertTrue(blocked["blocked"])
        self.assertEqual(blocked["spaces"][0]["action"], "blocked")
        self.retire(me, OWNER, code=409)
        self.assertEqual(blocked, self.preview(me))
        self.act("people.role", address=OTHER, role="owner")
        other = self.client(OTHER)
        self.retire(me, OWNER, review=self.preview(other), code=409)
        self.retire(me, OWNER)
        self.assertEqual(other.get("/api/session").json()["workspaces"][0]["role"], "owner")

    def test_solo_cascades_and_an_old_process_stays_closed_after_address_reuse(self):
        me = self.client(OWNER)
        old = self.preview(me)
        self.act("brain.add", text="Personal note")
        self.act("people.invite", address=OTHER)
        self.assertEqual(me.post("/api/exports", json={}).status_code, 200)
        self.retire(me, OWNER, review=old, code=409)
        self.retire(me, OWNER)
        with self.store.connect(False) as db:
            for table in ("workspaces", "members", "personal_exports", "entries", "organization", "invitations"):
                self.assertFalse(db.execute(f"SELECT 1 FROM {table}").fetchone(), table)
            self.assertFalse(db.execute("SELECT 1 FROM accounts WHERE address=?", (OWNER,)).fetchone())
            self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
        for target in ("session", "account/removal", "exports", "w/" + self.wid):
            self.assertEqual(me.get("/api/" + target).status_code, 410)
        with self.assertRaises(ClosedAccount):
            me.app.state.worker.tick()
        again = self.client(OWNER)
        self.assertNotEqual(old["instance"], self.preview(again)["instance"])
        self.assertEqual(again.get("/api/session").json()["workspaces"], [])
        self.assertEqual(me.get("/api/session").status_code, 410)
        self.assertEqual(me.post("/api/workspaces", json=dict(name="Stale")).status_code, 410)
        self.assertEqual(again.get("/api/session", headers={"X-Account-Instance": old["instance"]}).status_code, 410)
        self.retire(again, OWNER, review=old, code=409)

    def test_previously_departed_private_history_and_profile_are_removed_but_shared_work_stays(self):
        self.join(OTHER, "admin")
        me = self.client(OTHER)
        self.act("settings", OTHER, group="personal", values=dict(name="Old profile", title="Former role"))
        self.act("people.invite", OTHER, address=ADMIN)
        private = self.act("artifact.create", OTHER, name="Notes", text="Personal page")
        self.act("brain.add", OTHER, text="Personal memory")
        shared = self.act("artifact.create", OTHER, name="Guide", text="Earlier private draft")
        shared = self.act("artifact.edit", OTHER, **rev(shared), name="Guide", text="Approved copy")
        shared = self.act("artifact.share", OTHER, **rev(shared), scope="workspace")
        self.act("group.save", name="Editors", people=[OWNER, OTHER])
        self.act("people.report", address=OWNER, manager=OTHER)
        with self.open(OTHER) as ctx:
            ctx.db.execute("UPDATE organization SET month=month-1")
            ctx.db.execute("INSERT INTO binaries VALUES(?,?)", (private["id"], b"temporary"))
            ctx.db.execute("INSERT INTO submissions VALUES(?,?,?,?)", (self.wid, OTHER, "test-id", private["id"]))
        self.act("people.remove", address=OTHER)
        self.act("people.invite", address=OTHER)
        review = self.preview(me)
        self.assertEqual(review["spaces"], [])
        self.assertEqual(review["invitations"], 2)
        self.assertGreater(review["counts"]["private"], 0)
        self.retire(me, OTHER)
        with self.store.connect(False) as db:
            self.assertFalse(db.execute("SELECT 1 FROM entries WHERE id=?", (private["id"],)).fetchone())
            self.assertFalse(db.execute("SELECT 1 FROM binaries").fetchone())
            self.assertFalse(db.execute("SELECT 1 FROM submissions").fetchone())
            self.assertFalse(db.execute("SELECT 1 FROM invitations").fetchone())
            self.assertFalse(db.execute("SELECT 1 FROM revisions WHERE entry=?", (shared["id"],)).fetchone())
            for row in db.execute("SELECT chart FROM organization"):
                for term in (OTHER, "Old profile", "Former role"):
                    self.assertNotIn(term, row["chart"])
            self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
        self.assertEqual(self.get(shared)["text"], "Approved copy")
        self.assertEqual(self.get(shared)["owner"], account_removal.DELETED)
        self.assertEqual(self.items("group")[0]["people"], [OWNER])
        with self.denied(422):
            self.act("people.invite", address=account_removal.DELETED)
        again = self.client(OTHER)
        self.assertEqual(again.get("/api/session").json()["invitations"], [])
        self.join()
        with self.denied():
            self.act("artifact.delete", OTHER, **rev(self.get(shared)))
        self.assertEqual([a["name"] for a in self.items("artifact", OTHER)], ["Guide"])
        self.assertEqual(self.items("knowledge", OTHER), [])

    def test_room_keeps_only_existing_audience_and_pauses_shared_work(self):
        self.join(OTHER, "admin")
        self.join(ADMIN)
        me = self.client(OTHER)
        agent = self.act("agent.hire", OTHER, name="Editor", purpose="Proofread", scope="workspace")
        shared = self.act("room.save", OTHER, name="Newsroom", members=[ADMIN], agents=[agent["id"]])
        private = self.act("room.save", OTHER, name="Studio", agents=[agent["id"]])
        with self.open(OTHER) as ctx:
            thread = next(t for t in ctx.all("thread") if t["room"] == shared["id"])
            closed = next(t for t in ctx.all("thread") if t["room"] == private["id"])
        job = self.act("job.send", OTHER, prompt="/today", thread=thread["id"])
        scheduled = self.act("schedule.save", OTHER, agent=agent["id"], room=shared["id"],
                             prompt="/today", name="Each day")
        self.retire(me, OTHER)
        self.assertEqual(self.get(shared, ADMIN)["owner"], ADMIN)
        self.assertEqual(self.get(shared, ADMIN)["members"], [])
        self.assertEqual(self.get(job, ADMIN)["status"], "cancelled")
        self.assertEqual(self.get(job, ADMIN)["owner"], account_removal.DELETED)
        self.assertFalse(self.get(scheduled, ADMIN)["enabled"])
        self.assertEqual(self.get(scheduled, ADMIN)["owner"], ADMIN)
        self.assertEqual(self.get(agent)["owner"], account_removal.DELETED)
        for obj in (shared, thread, job, private, scheduled):
            with self.denied(404):
                self.get(obj)
        with self.open() as ctx:
            self.assertIsNone(ctx._load(closed["id"]))
            self.assertIsNone(ctx._load(private["id"]))
        self.assertEqual(self.act("job.send", ADMIN, thread=thread["id"], prompt="/today")["status"], "queued")

    def test_workspace_schedule_inherits_summary_only_and_rolled_back_failure_is_atomic(self):
        self.join()
        me = self.client(OTHER)
        agent = self.act("agent.hire", OTHER, name="Private specialist", purpose="Private")
        schedule = self.act("schedule.save", OTHER, agent=agent["id"], prompt="/today", name="Daily check")
        self.act("schedule.save", OTHER, agent=agent["id"], prompt="/today", name="Private schedule")
        self.act("schedule.options", OTHER, **rev(schedule), shared=True)
        with self.store.connect(True) as db:
            personal = workspaces.create_workspace(db, OTHER, "Private solo")
        before = self.preview(me)
        with patch.object(account_removal, "charts", side_effect=RuntimeError("Interrupt")):
            with self.assertRaisesRegex(RuntimeError, "Interrupt"):
                with self.store.connect(True) as db:
                    account_removal.remove(db, OTHER, account_removal.Confirmation(email=OTHER, review=before))
        self.assertEqual(self.preview(me), before)
        self.assertEqual(self.get(schedule, OTHER)["agent"], agent["id"])
        self.retire(me, OTHER)
        [inherited] = self.items("schedule")
        self.assertEqual(inherited["id"], schedule["id"])
        self.assertFalse(inherited["enabled"])
        self.assertTrue(inherited["ask"])
        self.assertEqual(inherited["prompt"], "/today")
        self.assertEqual(inherited["owner"], OWNER)
        self.assertEqual(inherited["thread"], self.main["id"])
        self.assertNotIn(agent["id"], json.dumps(inherited))
        self.assertNotIn(schedule["thread"], json.dumps(inherited))
        self.act("schedule.enable", **rev(inherited), enabled=True)
        with self.store.connect(False) as db:
            self.assertFalse(db.execute("SELECT 1 FROM workspaces WHERE id=?", (personal,)).fetchone())
            self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())

    def test_room_task_attribution_is_retired_and_reminders_cancelled(self):
        self.join()
        leader = self.hire(scope="workspace")
        room = self.act("room.save", name="Studio", agents=[leader["id"]], members=[OTHER])
        task = self.act("room.assign", **rev(room), assignee=OTHER, title="Check a figure", cadence="Daily")
        self.act("room.task", OTHER, **rev(task), operation="progress", note="Checking.")
        self.retire(self.client(OTHER), OTHER)
        record = self.get(task)
        self.assertEqual(record["state"], "cancelled")
        self.assertEqual(record["next"], 0)
        self.assertNotIn(OTHER, json.dumps(record))
        self.assertEqual(record["events"][1]["note"], "Checking.")
