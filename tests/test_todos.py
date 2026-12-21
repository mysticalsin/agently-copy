"""Triage uses separate private records. A decision cannot become a to-do."""

from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from app import todos
from app.server import snapshot
from tests.base import OWNER, OTHER, rev
from tests.jobs_base import RunCase


class Todos(RunCase):
    def queue(self, actor=OWNER):
        with self.open(actor) as ctx:
            return snapshot(ctx)["inbox"]["ids"]

    def decide(self, item, choice, **options):
        return self.act("todo.decide", **rev(item), choice=choice, **options)

    def promise(self, kind="mine", note=None, **values):
        note = note or self.act("brain.add", text="Agreed to check the trail.")
        return self.act("todo.create", title="Trail update", type=kind, note=rev(note),
                        due=values.pop("due", "2000-01-01"), **values)

    def test_calendar_days_snooze_and_restart_over_spring_forward(self):
        def stamp(day, hour):
            return int(datetime(2025, 3, day, hour, tzinfo=ZoneInfo("America/Los_Angeles")).timestamp() * 1000)

        with patch("app.todos.now", return_value=stamp(8, 16)):
            self.act("settings", group="personal", values={"zone": "America/Los_Angeles"})
            task = self.act("todo.create", title="Team review", due="2025-03-12")
            promise = self.promise(due="2025-03-08")
            self.assertEqual([task["wake"], promise["wake"]], [stamp(10, 0), stamp(9, 0)])
            self.assertEqual(self.queue(), [])
            item = self.act("todo.create", title="Meeting")
            later = self.decide(item, "tomorrow")
            self.assertEqual(later["wake"], stamp(9, 9))
        self.restart()
        for tick, expected in [(stamp(8, 23), []), (stamp(9, 0), [promise]), (stamp(9, 9), [promise, later]),
                               (stamp(10, 0), [promise, later, task])]:
            with self.store.connect(True) as db:
                todos.wake(db, tick)
            self.assertEqual(set(self.queue()), {x["id"] for x in expected})
        with self.denied(409):
            self.decide(later, "done")
        item = self.get(item)
        snoozed = self.decide(item, "week")
        self.assertNotIn(item["id"], self.queue())
        self.decide(snoozed, "restore")
        self.assertIn(item["id"], self.queue())

    def test_bulk_clear_review_preserves_drafts_promises_questions_and_approvals(self):
        self.join()
        one = self.act("todo.create", title="First")
        two = self.act("todo.create", title="Second")
        promise = self.promise()
        draft = self.act("mail.prepare", thread=self.main["id"], to=["reader@example.invalid"],
                         subject="Subject", text="Review please")
        question = self.advance(self.send("/page Map"))
        approval = self.advance(self.send("/file Guide.txt | Reviewed"))
        protected = {item["id"] for item in [promise, draft, question, approval]}
        self.assertEqual(set(self.queue()), protected | {one["id"], two["id"]})
        for invalid in ([one], [one, two, draft], [one, one], [one, promise]):
            with self.denied(409):
                self.act("todo.clear", items=list(map(rev, invalid)))
        with self.denied(404):
            self.decide(approval, "done")
        revised = self.act("todo.edit", **rev(one), title="New first")
        with self.denied(409):
            self.act("todo.clear", items=[rev(one), rev(two)])
        self.assertEqual(self.act("todo.clear", items=[rev(revised), rev(two)]), {"count": 2})
        self.assertEqual(set(self.queue()), protected)
        self.assertEqual(self.queue(OTHER), [])
        with self.denied(404):
            self.act("todo.decide", OTHER, **rev(one), choice="restore")
        self.decide(self.get(one), "restore")
        self.assertIn(one["id"], self.queue())

    def test_promise_tracks_exact_approved_source_and_private_followup(self):
        self.join()
        for note in (self.act("brain.add", text="Unreviewed", sourceType="Imported"),
                     self.act("brain.add", text="Shared", scope="workspace"),
                     self.act("brain.add", text="Private to specialist", agent=self.hire()["id"])):
            with self.denied(422):
                self.promise(note=note)
        note = self.act("brain.add", text="Rae promised to check the path")
        item = self.promise("theirs", note)
        self.assertEqual(self.items("todo", OTHER), [])
        with self.denied(422):
            self.promise("theirs", note)
        with self.denied(422):
            self.decide(item, "done")
        spec = dict(to=["reader@example.invalid"], subject="Path", text="How is the work going?")
        job = self.act("todo.followup", **rev(item), **spec)
        self.assertEqual(job["wait"], "draft")
        with self.denied(422):
            self.act("todo.followup", **rev(self.get(item)), **spec)
        self.assertEqual(self.items("artifact"), [])
        self.respond(job, "deny")
        self.assertIn(item["id"], self.queue())
        src = self.get(note["source"])
        disabled = self.act("source.toggle", **rev(src), enabled=False)
        self.assertEqual(self.queue(), [])
        with self.denied(422):
            self.act("todo.followup", **rev(self.get(item)), **spec)
        self.act("source.toggle", **rev(disabled), enabled=True)
        self.assertIn(item["id"], self.queue())
        self.act("brain.edit", **rev(note), text="Updated", title="Changed")
        self.assertEqual(self.queue(), [])
        with self.denied(422):
            self.decide(self.get(item), "not-promise")
        self.decide(self.get(item), "dismiss")

    def test_delegate_stop_retry_denial_edit_recovery_and_approved_artifact(self):
        task = self.act("todo.create", title="Check the route", text="Verify the bridge.")
        run = self.act("todo.delegate", **rev(task), instructions="/page Checklist")
        self.assertEqual(self.queue(), [])
        with self.denied(422):
            self.decide(self.get(task), "done")
        stopped = self.act("job.stop", **rev(run))
        self.assertEqual(self.queue(), [task["id"]])
        req = self.advance(self.act("job.retry", id=stopped["id"]))
        self.assertEqual(req["proposal"]["text"], "Check the route\nVerify the bridge.")
        self.assertEqual(self.queue(), [req["id"]])
        self.respond(req, "deny")
        self.assertEqual(self.queue(), [task["id"]])
        updated = self.act("todo.edit", **rev(self.get(task)), title="New plan")
        with self.denied(422):
            self.act("job.retry", id=req["id"])
        req = self.advance(self.act("todo.delegate", **rev(updated), instructions="/page Checklist"))
        saved = self.advance(self.respond(req))
        self.assertEqual(self.get(saved["output"])["text"].strip(), "New plan")
        self.assertEqual(self.get(task)["state"], "delegated")
        self.assertEqual(self.decide(self.get(task), "done")["state"], "done")

    def test_followup_replacement_and_source_change_revoke_stale_approval(self):
        item = self.promise("theirs")
        spec = dict(to=["team@example.invalid"], subject="Handover", text="Please share the notes.")
        old = self.act("todo.followup", **rev(item), **spec)
        next_job = self.act("mail.replace", **rev(old), **spec)
        self.assertEqual(self.get(item)["followup"], next_job["id"])
        self.assertEqual(next_job["followupFor"], item["id"])
        self.respond(next_job, "deny")
        newer = self.act("job.retry", id=next_job["id"])
        self.assertEqual(self.get(item)["followup"], newer["id"])
        source = self.items("source")[0]
        self.act("source.toggle", **rev(source), enabled=False)
        with self.denied(422):
            self.respond(newer)
        with self.denied(422):
            self.act("mail.replace", **rev(newer), **spec)
        self.respond(newer, "deny")
        self.assertEqual(self.items("artifact"), [])

    def test_brief_is_personal_and_cannot_be_handed_off(self):
        first = self.act("todo.create", title="Remember the route")
        answer = self.advance(self.send("What needs me?"))
        self.assertIn(first["title"], answer["result"])
        agent = self.hire()
        with self.denied(422):
            self.send("Inspect", handoff=answer["id"], delegate=agent["id"])
        self.assertEqual(self.advance(self.send("/needs", delegate=agent["id"]))["status"], "failed")
        for bad in ("2025/04/05", "2025-02-30", "1000-03-02", "20251215"):
            with self.denied(422):
                self.act("todo.create", title="No", due=bad)
