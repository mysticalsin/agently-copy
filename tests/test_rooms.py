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


class StandingWork(RoomCase):
    def setUp(self):
        super().setUp()
        self.spec = dict(workers=[self.doer["id"], self.leader["id"]], reviewer=self.reviewer["id"],
                         parallel=2)
        self.knowledge = self.act("brain.add", scope="workspace", text="Ridge trail is open. Bring water.")
        self.act("brain.add", text="Private ridge account.")
        self.act("brain.add", scope="room", room=self.room["id"], agent=self.doer["id"],
                 text="Only the analyst may read the ridge password.")

    def propose(self, version=0, actor=None, **options):
        args = dict(room=self.room["id"], revision=version, **(options or {"spec": self.spec}))
        return self.act("workflow.propose", actor, **args) if actor else self.act("workflow.propose", **args)

    def decide(self, plan, accept=True):
        return self.act("workflow.decide", **rev(plan), accept=accept)

    def test_proposal_version_pause_restore_and_stale_decisions(self):
        with self.denied():
            self.propose(actor=OTHER)
        with self.denied(422):
            self.propose(spec={**self.spec, "reviewer": self.doer["id"]})
        proposal = self.propose()
        self.assertFalse(self.items("workflow"))
        with self.denied():
            self.act("workflow.decide", OTHER, **rev(proposal), accept=True)
        self.edit(name="Study 2")
        with self.denied(422):
            self.decide(proposal)
        self.decide(proposal, False)
        first = self.decide(self.propose())
        second = self.decide(self.propose(first["version"], spec={**self.spec, "parallel": 1}))
        self.assertEqual(second["spec"]["parallel"], 1)
        with self.denied():
            self.act("workflow.pause", OTHER, **rev(second))
        paused = self.act("workflow.pause", **rev(second))
        self.assertTrue(paused["paused"])
        self.assertEqual(self.advance(self.send("/work Ridge"))["status"], "failed")
        older = self.decide(self.propose(paused["version"], restore=first["revision"]))
        self.assertTrue(older["paused"])
        self.assertEqual(older["spec"]["parallel"], 2)
        active = self.decide(self.propose(older["version"], resume=True))
        self.assertEqual(active["number"], 4)
        self.assertFalse(active["paused"])
        self.assertEqual(len(self.items("workflowVersion", OTHER)), 4)

    def test_two_parallel_cards_review_resume_and_human_save(self):
        self.spec.update(delivery="Review a page")
        flow = self.decide(self.propose())
        job = self.send("/work Ridge\nWater")
        job = self.advance(job, 4)
        self.assertEqual(job["phase"], "coordinate")
        self.assertEqual([self.get(card["work"])["status"] for card in job["cards"]], ["running"] * 2)
        self.act("workflow.pause", **rev(flow))
        self.restart()
        proposal = self.advance(job, 7)
        self.assertEqual(proposal["wait"], "approval")
        self.assertFalse(self.items("artifact"))
        self.assertIn("Verbatim check", proposal["proposal"]["text"])
        self.assertNotIn("Private ridge", proposal["proposal"]["text"])
        self.assertNotIn("password", proposal["proposal"]["text"])
        for card in proposal["cards"]:
            work, review = self.get(card["work"]), self.get(card["review"])
            self.assertNotEqual(work["agent"], review["agent"])
            self.assertEqual(work["parentJob"], job["id"])
            self.assertEqual(work["status"], review["status"])
            self.assertEqual(review["status"], "completed")
        self.act("job.respond", **rev(proposal), choice="approve")
        self.restart()
        self.assertEqual(self.advance(job)["status"], "completed")
        [result] = self.items("artifact", OTHER)
        self.assertEqual(result["room"], self.room["id"])
        self.assertEqual(result["text"], proposal["proposal"]["text"])

    def test_stop_cascades_and_late_source_loss_prevents_write(self):
        self.spec.update(delivery="Review a page")
        self.decide(self.propose())
        job = self.advance(self.send("/work Ridge\nRidge two"), 4)
        self.act("job.stop", **rev(job))
        self.assertEqual({j["status"] for j in self.items("job")}, {"cancelled"})
        another = self.advance(self.act("job.retry", id=job["id"]), 12)
        self.assertEqual(another["wait"], "approval")
        self.act("job.respond", **rev(another), choice="approve")
        self.act("source.toggle", **rev(self.get(self.knowledge["source"])), enabled=False)
        self.assertEqual(self.advance(another)["status"], "failed")
        self.assertFalse(self.items("artifact"))

    def test_member_loss_stops_parent_and_children_and_pause_skips_schedule(self):
        flow = self.decide(self.propose())
        job = self.send("/work Ridge", actor=OTHER)
        self.act("job.respond", **rev(job), choice="approve")
        self.advance(job, 4)
        self.act("people.remove", address=OTHER)
        self.assertEqual({j["status"] for j in self.items("job")}, {"cancelled"})
        schedule = self.act("schedule.save", agent=self.leader["id"], room=self.room["id"],
                            name="Weekly", prompt="/work Ridge", at="14:00")
        self.act("workflow.pause", **rev(flow))
        self.worker.tick(schedule["next"])
        updated = self.get(schedule)
        self.assertEqual(updated["skipped"], 1)
        self.assertFalse(updated["last"])

    def test_unavailable_evidence_is_an_explicit_failure(self):
        self.decide(self.propose())
        job = self.advance(self.send("/work Nonexistent"), 12)
        self.assertEqual(job["status"], "failed")
        work = self.get(job["cards"][0]["work"])
        self.assertIn("No shared evidence", work["result"])
        self.assertFalse(self.items("artifact"))
