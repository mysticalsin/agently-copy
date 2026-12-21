"""A person can rank only their own outstanding decisions, without deciding them."""

from unittest.mock import patch

from app import attention
from app.server import snapshot
from app.store import now
from tests.base import Case, OTHER, OWNER, rev
from tests.test_mail import NOTE


class AttentionOrder(Case):
    def setUp(self):
        super().setUp()
        self.member = self.hire("Writer")
        self.writer = next(i for i in self.items("thread") if i["target"] == self.member["id"])
        self.a = self.draft("First", self.main)
        self.b = self.draft("Second", self.writer)
        self.c = self.draft("Third", self.main)
        # Give all three a deterministic order, independent of CPU or clock resolution.
        with self.open() as ctx:
            for index, item in enumerate([self.a, self.b, self.c]):
                ctx.db.execute("UPDATE entries SET updated=? WHERE id=?", (now()-3000+index*100, item["id"]))

    def draft(self, name, thread):
        return self.act("mail.prepare", thread=thread["id"], **{**NOTE, "subject": name})

    def inbox(self, actor=OWNER):
        with self.open(actor) as ctx:
            return snapshot(ctx)["inbox"]

    def move(self, item, position=0, previous=None):
        order = previous or self.inbox()
        self.act("attention.move", id=item["id"], position=position,
                 previous=order["ids"], version=order["version"])

    def test_one_day_positions_outlive_new_requests_then_the_preference_survives(self):
        self.assertEqual(self.inbox()["ids"], [i["id"] for i in (self.c, self.b, self.a)])
        self.move(self.b)
        later = self.draft("Fourth", self.main)
        pinned = self.inbox()
        self.assertEqual(pinned["ids"], [i["id"] for i in (self.b, self.c, self.a, later)])
        self.assertTrue(pinned["learned"])
        self.assertGreater(pinned["expires"], now()+attention.DAY-5000)
        with self.store.connect(True) as db:
            attention.expire(db, pinned["expires"]+1)
        with patch.object(attention, "now", return_value=pinned["expires"]+5000):
            current = self.inbox()
            self.assertEqual(current["expires"], 0)
            self.assertEqual(current["ids"], [i["id"] for i in (self.b, later, self.c, self.a)])
        self.act("attention.reset", version=current["version"])
        self.assertEqual(self.inbox()["ids"], [i["id"] for i in (later, self.c, self.b, self.a)])
        self.assertFalse(self.inbox()["learned"])
        self.assertEqual([j["wait"] for j in self.items("job")], ["draft"]*4)

    def test_rejected_stale_and_foreign_moves_never_change_the_approver_or_jobs(self):
        self.join()
        origin = self.inbox()
        self.assertEqual(self.inbox(OTHER)["ids"], [])
        with self.denied(422):
            self.act("attention.move", OTHER, id=self.a["id"], position=0, previous=[], version=0)
        self.move(self.a)
        with self.denied(409):
            self.move(self.c, 1, origin)
        version = self.inbox()
        self.act("job.respond", **rev(self.c), choice="deny")
        with self.denied(409):
            self.move(self.a, 1, version)
        self.assertEqual(self.inbox()["ids"], [self.a["id"], self.b["id"]])
        with self.denied(409):
            self.act("attention.reset", version=origin["version"])
        self.assertEqual(self.get(self.a)["version"], self.a["version"])
        self.assertEqual(self.inbox(OTHER)["version"], 0)

    def test_room_gate_moves_from_owners_attention_to_requester_only(self):
        self.join()
        agent = self.hire(scope="workspace")
        room = self.act("room.save", name="Report", agents=[agent["id"]], location="Local", members=[OTHER])
        thread = next(t for t in self.items("thread") if t.get("room") == room["id"])
        gate = self.act("job.send", OTHER, thread=thread["id"], prompt="/page Summary | Text")
        self.assertIn(gate["id"], self.inbox()["ids"])
        self.assertNotIn(gate["id"], self.inbox(OTHER)["ids"])
        self.act("job.respond", **rev(gate), choice="approve")
        from app.worker import Worker
        worker = Worker(self.store, self.config)
        self.addCleanup(worker.close)
        worker.tick()
        worker.tick()
        self.assertNotIn(gate["id"], self.inbox()["ids"])
        self.assertIn(gate["id"], self.inbox(OTHER)["ids"])
        self.act("people.remove", address=OTHER)
        self.join()
        self.assertNotIn(gate["id"], self.inbox(OTHER)["ids"])
