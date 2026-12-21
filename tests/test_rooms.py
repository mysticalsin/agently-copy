from app import brain
from app.worker import Worker
from tests.base import Case, OTHER, rev


class RoomCase(Case):
    def setUp(self):
        super().setUp()
        self.join()
        self.leader = self.hire(name="Team lead", scope="workspace")
        self.doer = self.hire(name="Analyst", scope="workspace")
        self.reviewer = self.hire(name="Reviewer", scope="workspace")
        self.roster = [a["id"] for a in (self.leader, self.doer, self.reviewer)]
        self.options = dict(name="Study", agents=self.roster, members=[OTHER], location="Local")
        self.room = self.act("room.save", **self.options)
        self.thread = next(t["id"] for t in self.items("thread") if t["room"] == self.room["id"])
        self.restart()

    def restart(self):
        self.worker = Worker(self.store, self.config)
        self.addCleanup(self.worker.close)

    def edit(self, **values):
        self.options.update(values)
        self.room = self.act("room.save", **rev(self.get(self.room)), **self.options)

    def advance(self, job, count=2):
        for _ in range(count):
            self.worker.tick()
        return self.get(job)

    def send(self, text, **kwargs):
        return self.act("job.send", thread=self.thread, prompt=text, **kwargs)


class RoomDecisions(RoomCase):
    def test_local_member_request_owner_gate_restarts_feedback_and_visibility(self):
        job = self.send("/draft Guidelines | Use B6 stock.", actor=OTHER)
        self.assertEqual(job["wait"], "room")
        self.assertEqual(self.get(self.room)["goal"], job["prompt"])
        self.assertEqual(self.advance(job)["started"], 0)
        with self.denied():
            self.act("job.respond", OTHER, choice="approve", **rev(job))
        self.act("job.respond", choice="approve", **rev(job))
        self.restart()
        draft = self.advance(job)
        self.assertEqual(draft["wait"], "approval")
        with self.denied():
            self.act("job.respond", choice="approve", **rev(draft))
        declined = self.act("job.respond", OTHER, choice="deny", **rev(draft))
        note = self.act("room.feedback", OTHER, text="Choose recycled stock.", **rev(declined))
        self.assertEqual(note["room"], self.room["id"])
        self.assertFalse(self.items("artifact"))
        with self.open() as ctx:
            self.assertFalse(brain.search(ctx, "recycled", self.doer["id"]))
            [match] = brain.search(ctx, "recycled", self.doer["id"], self.room)
            self.assertEqual(match["id"], note["id"])
        self.edit(members=[], shared=False)
        with self.denied(404):
            self.get(note, OTHER)

    def test_owner_denies_then_retry_needs_a_fresh_decision(self):
        job = self.send("/today", actor=OTHER)
        stopped = self.act("job.respond", choice="deny", **rev(job))
        self.assertEqual(stopped["status"], "denied")
        attempt = self.act("job.retry", OTHER, id=job["id"])
        self.assertEqual(attempt["wait"], "room")
        self.edit(permission="Read only")
        self.assertEqual(self.get(attempt)["status"], "cancelled")
        with self.denied(409):
            self.act("job.respond", choice="approve", **rev(attempt))
        result = self.advance(self.send("/page Now | text"))
        self.assertEqual(result["status"], "failed")
        self.assertIn("Read only", result["result"])
        with self.denied(422):
            self.edit(permission="Just do it")
