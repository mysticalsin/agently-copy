"""The local limit belongs to the person running the work on this database."""

from app import jobs, workspaces
from app.server import snapshot
from tests.base import OWNER, OTHER, rev
from tests.jobs_base import RunCase


class Queue(RunCase):
    def more(self, count):
        ids = [self.hire("Analyst "+str(i))["id"] for i in range(count)]
        return [t["id"] for t in self.items("thread") if t["target"] in ids]

    def test_three_across_workspaces_an_independent_peer_and_restart(self):
        self.join()
        with self.store.connect(True) as db:
            space = workspaces.create_workspace(db, OWNER, "Other project")
        first = [self.send("/today", thread=t) for t in [self.main["id"], *self.more(2)]]
        with self.open(wid=space) as ctx:
            fourth = jobs.submit(ctx, jobs.Send(thread=ctx.all("thread")[0]["id"], prompt="/today"))
        peer = self.act("job.send", OTHER, thread=self.items("thread", OTHER)[0]["id"], prompt="/today")
        self.worker.tick()
        self.assertEqual([self.get(j)["status"] for j in first], ["running"]*3)
        self.assertEqual(self.get(peer, OTHER)["status"], "running")
        with self.open(wid=space) as ctx:
            queue = [e for e in snapshot(ctx)["entries"] if e["kind"] == "job"]
            self.assertEqual([e.get("queuedFor") for e in queue], ["capacity"])
            self.assertNotIn("queuedFor", ctx.get(fourth["id"]))
        self.worker.close()
        self.restart()
        self.worker.tick()
        with self.open(wid=space) as ctx:
            self.assertEqual(ctx.get(fourth["id"])["status"], "running")
        self.assertEqual([self.get(j)["status"] for j in first], ["completed"]*3)
        self.assertEqual(self.get(peer, OTHER)["status"], "completed")

    def test_oldest_eligible_task_starts_and_waiting_decisions_do_not_consume_slots(self):
        a, b, c, d, e = self.more(5)
        first = self.send("/page Notes | Please review")
        second = self.send("/today")
        others = [self.send("/today", thread=t) for t in (a, b, c, d, e)]
        self.worker.tick()
        self.assertEqual(self.get(first)["status"], "running")
        self.assertEqual(self.get(second)["status"], "queued")
        self.assertEqual([self.get(j)["status"] for j in others], ["running"]*2+["queued"]*3)
        with self.open() as ctx:
            reasons = {j["id"]: j.get("queuedFor") for j in snapshot(ctx)["entries"] if j["kind"] == "job"}
            self.assertEqual(reasons[second["id"]], "chat")
            self.assertEqual(reasons[others[-1]["id"]], "capacity")
        self.worker.tick()
        self.assertEqual(self.get(first)["status"], "waiting")
        self.assertEqual(self.get(second)["status"], "running")
        self.assertEqual([self.get(j)["status"] for j in others], ["completed"]*2+["running"]*2+["queued"])
        self.act("job.stop", **rev(others[-1]))
        self.assertEqual(self.get(others[-1])["status"], "cancelled")
        self.worker.tick()
        self.assertEqual(self.get(first)["status"], "waiting")
        self.assertFalse(self.items("artifact"))

    def test_local_room_uses_host_capacity_without_changing_who_owns_the_result(self):
        self.join()
        specialist = self.hire("Reader", scope="workspace")
        room = self.act("room.save", name="Team", members=[OTHER], agents=[specialist["id"]], location="Local")
        thread = next(t for t in self.items("thread") if t.get("room") == room["id"])
        busy = [self.send("/today", thread=t) for t in self.more(3)]
        job = self.act("job.send", OTHER, thread=thread["id"], prompt="/today")
        self.respond(job)
        self.worker.tick()
        self.assertEqual(self.get(job)["status"], "queued")
        with self.open(OTHER) as ctx:
            visible = [e for e in snapshot(ctx)["entries"] if e["kind"] == "job"]
            self.assertEqual([j["queuedFor"] for j in visible], ["room"])
            self.assertFalse(set(j["id"] for j in visible) & set(j["id"] for j in busy))
        self.assertEqual(self.advance(job)["status"], "completed")
        self.assertEqual(self.get(job)["owner"], OTHER)

    def test_local_chat_accepts_more_than_twenty_and_respects_per_turn_stop(self):
        queue = [self.send("/today") for _ in range(23)]
        self.worker.tick()
        self.act("job.stop", **rev(queue[1]))
        self.worker.tick()
        self.assertEqual([self.get(j)["status"] for j in queue[:4]],
                         ["completed", "cancelled", "running", "queued"])
        self.assertEqual(self.get(queue[1])["started"], 0)
        for _ in range(len(queue)):
            self.worker.tick()
        self.assertEqual(len([j for j in self.items("job") if j["status"] == "completed"]), 22)

    def test_existing_lower_resource_cap_survives_until_an_admin_resets_it(self):
        with self.open() as ctx:
            ctx.db.execute("UPDATE workspaces SET options=? WHERE id=?", ('{"parallel":1}', self.wid))
        self.act("settings", group="workspace", values={"effort": "Low"})
        tasks = [self.send("/today", thread=t) for t in self.more(4)]
        self.worker.tick()
        self.assertEqual([self.get(j)["status"] for j in tasks], ["running"]+["queued"]*3)
        self.act("settings", group="workspace", values={"parallel": 3})
        self.worker.tick()
        self.assertEqual([self.get(j)["status"] for j in tasks], ["completed"]+["running"]*3)
        with self.denied(422):
            self.act("settings", group="workspace", values={"parallel": 2})
