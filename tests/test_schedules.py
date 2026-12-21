"""Real recurrence dispatch, late recovery and disclosure boundaries."""
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app import schedule_log, schedules
from app.server import app_for
from app.worker import Worker
from tests.base import Case, OWNER, OTHER, rev

HOUR = 3_600_000


class Schedules(Case):
    def setUp(self):
        super().setUp()
        self.worker = Worker(self.store, self.config)
        self.addCleanup(self.worker.close)

    def create(self, **values):
        return self.act("schedule.save", **{
            "agent": self.lead["id"], "name": "Daily rounds", "prompt": "/today",
            "frequency": "Hourly", "at": "00:00", "endHour": 23, **values})

    def open_api(self, actor=OWNER):
        return self.enterContext(TestClient(app_for(self.path, actor, background=False),
                                           base_url="http://127.0.0.1", headers={"x-agently": "local"}))

    def finish(self, job):
        self.worker.tick()
        self.worker.tick()
        return self.get(job)

    def test_long_gap_resumes_only_latest_group_drilldown_pagination_and_delete(self):
        item = self.create()
        base = item["next"]
        self.worker.tick(base + 149 * HOUR + 41_000)
        self.worker.close()
        item = self.get(item)
        self.assertEqual((item["next"], item["skipped"]), (base + 150 * HOUR, 149))
        [job] = self.items("job")
        self.assertEqual((job["scheduledFor"], job["trigger"]), (base + 149 * HOUR, "Scheduled"))
        api = self.open_api()
        prefix = f"/api/w/{self.wid}"
        state = api.get(f"{prefix}/item/{item['id']}").json()
        [gap] = state["gaps"]
        self.assertEqual(gap["count"], 149)
        url = f"{prefix}/schedules/{item['id']}/gaps/{gap['id']}"
        first = api.get(url).json()
        self.assertEqual(len(first["times"]), 100)
        second = api.get(url, params={"before": first["before"]}).json()
        self.assertEqual(second["before"], 0)
        self.assertEqual(first["times"] + second["times"], [base+i*HOUR for i in reversed(range(149))])
        self.assertEqual(api.get(url, params={"before": 2**64}).status_code, 422)
        self.act("schedule.delete", **rev(item))
        self.assertEqual(api.get(url).status_code, 404)
        with self.open() as ctx:
            self.assertEqual(ctx.one("SELECT count(*) FROM skipped_times")[0], 0)
            self.assertEqual(ctx.one("SELECT count(*) FROM schedule_gaps")[0], 0)
        self.assertEqual(self.get(job)["schedule"], item["id"])

    def test_away_policy_groups_consecutive_skips_and_never_replays_them(self):
        item = self.create(away="Skip")
        base = item["next"]
        self.worker.tick(base + 3*HOUR + 60_000)
        self.worker.tick(base + 4*HOUR + 61_000)
        self.assertFalse(self.items("job"))
        with self.open() as ctx:
            [gap] = schedule_log.recent(ctx, item)
            self.assertEqual((gap["first"], gap["last"], gap["count"]), (base, base+4*HOUR, 5))
        self.worker.tick(base + 5*HOUR + 59_999)
        [latest] = self.items("job")
        self.assertEqual(latest["scheduledFor"], base+5*HOUR)
        self.worker.tick(base + 6*HOUR + 60_000)
        with self.open() as ctx:
            rows = schedule_log.recent(ctx, item)
            self.assertEqual([r["count"] for r in rows], [1, 5])
            self.assertEqual(rows[0]["preceding"], latest["id"])
        self.assertEqual(len(self.items("job")), 1)

    def test_run_now_preserves_old_pending_question_and_retries_are_serial(self):
        item = self.create(prompt="/page Notes")
        first = self.act("schedule.run", **rev(item))
        with self.denied(422):
            self.act("schedule.run", **rev(first))
        question = self.finish(first["last"])
        self.assertEqual(question["wait"], "question")
        again = self.act("schedule.run", **rev(first))
        completed = self.finish(again["last"])
        self.assertEqual(completed["trigger"], "Run now")
        self.assertNotEqual(question["id"], completed["id"])
        dismissed = self.act("job.respond", **rev(completed), choice="deny")
        retry = self.act("job.retry", id=dismissed["id"])
        self.assertEqual(self.get(item)["last"], retry["id"])
        self.assertEqual(retry["trigger"], "Retry")
        with self.denied(422):
            self.act("job.retry", id=dismissed["id"])
        self.act("job.stop", **rev(retry))
        self.worker.tick(item["next"])
        self.assertIn("answer", self.get(item)["reason"])
        self.assertEqual(self.get(question)["status"], "waiting")
        self.assertEqual(len(self.items("job")), 3)
        self.act("job.respond", **rev(question), choice="deny")
        self.worker.tick(self.get(item)["next"])
        self.assertFalse(self.get(item)["reason"])
        self.assertEqual(len(self.items("job")), 4)

    def test_weekends_once_and_extra_review_ceiling(self):
        def weekday(at):
            return int(datetime.fromisoformat(at).replace(tzinfo=timezone.utc).timestamp()*1000)
        item = self.create(skipWeekends=True, frequency="Daily", at="07:00")
        self.assertEqual(schedules.upcoming(item, weekday("2026-07-17T07:00")), weekday("2026-07-20T07:00"))
        with self.denied(422):
            self.create(skipWeekends=True, frequency="Weekdays", days=[5, 6])
        with self.denied(422):
            self.create(skipWeekends=True, frequency="Once", onDate="2030-01-06")
        self.act("agent.change", **rev(self.lead), changes={"permission": "Just do it"})
        item = self.create(prompt="/page Review | Review me", ask=True)
        started = self.act("schedule.run", **rev(item))
        self.assertEqual(self.finish(started["last"])["wait"], "approval")
        self.assertFalse(self.items("artifact"))

    def test_personal_schedule_share_exposes_plan_only_and_revokes_live_access(self):
        self.join()
        private = self.create(prompt="/page Personal | Check this")
        self.worker.tick(private["next"]+HOUR)
        full = self.get(private)
        me, other = self.open_api(), self.open_api(OTHER)
        url = f"/api/w/{self.wid}"
        key = f"{url}/item/{private['id']}"
        self.assertEqual(other.get(key).status_code, 404)
        item = self.act("schedule.options", **rev(full), shared=True, notify=False)
        shared = other.get(key).json()
        self.assertEqual(shared["scope"], "workspace")
        self.assertEqual(shared["prompt"], item["prompt"])
        self.assertTrue(shared["summary"])
        self.assertNotIn("gaps", shared)
        self.assertNotIn("thread", shared)
        self.assertNotIn("notify", shared)
        self.assertIn(item["name"], other.get(url + "/schedules.ics").text)
        for private_id in (item["last"], item["thread"], item["agent"]):
            self.assertNotIn(private_id, other.get(url).text)
        gap = me.get(key).json()["gaps"][0]
        self.assertEqual(other.get(f"{url}/schedules/{item['id']}/gaps/{gap['id']}").status_code, 403)
        for op, values in [("run", {}), ("options", {"notify": True}), ("delete", {}),
                           ("enable", {"enabled": False})]:
            with self.denied(403):
                self.act("schedule." + op, actor=OTHER, **rev(item), **values)
        self.act("schedule.options", **rev(item), shared=False)
        self.assertEqual(other.get(key).status_code, 404)
        self.assertNotIn(item["id"], other.get(url).text)
        self.assertNotIn(item["name"], other.get(url + "/schedules.ics").text)

    def test_room_sharing_lead_recheck_and_disappearing_owner(self):
        self.join()
        a = self.hire("Writer", scope="workspace")
        b = self.hire("Reviewer", scope="workspace")
        spec = dict(name="Editorial", agents=[a["id"], b["id"]], members=[OTHER])
        room = self.act("room.save", **spec)
        with self.denied(422):
            self.create(agent=b["id"], room=room["id"], leadJob=True)
        plan = self.create(agent=a["id"], room=room["id"], leadJob=True)
        self.assertFalse(plan["notify"])
        with self.denied(422):
            self.act("schedule.options", **rev(plan), shared=True)
        self.assertEqual(self.get(plan, OTHER)["thread"], plan["thread"])
        self.act("room.save", **rev(room), **spec, lead=b["id"])
        plan = self.get(plan)
        self.assertFalse(plan["enabled"])
        with self.denied(422):
            self.act("schedule.enable", **rev(plan), enabled=True)
        with self.denied(422):
            self.act("schedule.run", **rev(plan))
        # Recovery from an older interrupted membership migration cannot stall
        # due work in this or another workspace.
        normal = self.create()
        stale = self.act("schedule.save", actor=OTHER, room=room["id"], agent=b["id"], name="Old",
                         prompt="/today", **{k: normal[k] for k in ("at", "frequency", "endHour")})
        with self.open() as ctx:
            ctx.db.execute("DELETE FROM members WHERE workspace=? AND address=?", (self.wid, OTHER))
        self.worker.tick(normal["next"])
        self.assertFalse(self.get(stale)["enabled"])
        self.assertTrue(self.get(normal)["last"])
