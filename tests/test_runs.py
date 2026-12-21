from datetime import datetime
from threading import Event
from zoneinfo import ZoneInfo
from unittest.mock import patch

from app.worker import local_model

from app import schedules
from app.store import now
from tests.base import OTHER, rev
from tests.jobs_base import RunCase


class Runs(RunCase):
    def test_local_accounting_omits_unreported_or_malformed_counts(self):
        with patch("app.worker.httpx.Client") as client:
            response = client.return_value.__enter__.return_value.post.return_value
            for partial in ({}, {"eval_count": -2}, {"eval_count": "87"}, {"eval_count": True},
                            {"prompt_eval_count": 3.2}, {"total_duration": {"invalid": True}}):
                response.json.return_value = dict(message={"content": "Ready."}, **partial)
                self.assertEqual(local_model({}), ("Ready.", {}))
            counts = dict(prompt_eval_count=0, eval_count=56)
            response.json.return_value = dict(message={"content": "Ready."}, **counts)
            self.assertEqual(local_model({}), ("Ready.", counts))

    def test_catalog_setup_and_atomic_team_hire(self):
        spec = dict(template="Meeting prep")
        agent = self.act("catalog.hire", **spec)
        self.assertEqual(agent["id"], self.act("catalog.hire", **spec)["id"])
        for stage in ("apps", "schedule", "checks"):
            agent = self.act("agent.setup", **rev(agent), stage=stage, tools=["Brain"])
        self.assertEqual((agent["setup"], agent["tools"]), ("", ["Brain"]))
        proposal = self.advance(self.send("/team Finance team"))
        self.assertEqual(proposal["teamProposal"], "Finance team")
        data = dict(template="Finance team", name="Finance", proposal=proposal["id"],
                    names={"Ledger": "Payments"}, schedules=["Monday’s numbers", "Overdue invoices"])
        self.assertFalse(self.items("room"))
        with self.denied(422):
            self.act("team.hire", **data, choices={"Weekly numbers": "skip"})
        self.assertEqual(len(self.items("agent")), 2)
        result = self.act("team.hire", **data, choices={"Bookkeeper": agent["id"]})
        self.assertEqual(self.get(result["roster"]["Ledger"])["name"], "Payments")
        self.assertEqual(len(self.items("schedule")), 2)
        self.assertTrue(all(not i["enabled"] and not i["room"] for i in self.items("schedule")))
        with self.denied(422):
            self.act("team.hire", **data)

    def test_revenue_skill_data_enablement_and_revocation(self):
        self.join()
        skill = "Revenue report"
        with self.denied():
            self.act("skill.set", OTHER, key=skill, enabled=True, previous=False)
        with self.denied(422):
            self.hire(skills=[skill])
        self.act("skill.set", key=skill, enabled=True, previous=False)
        agent = self.hire(skills=[skill])
        file = self.act("artifact.create", name="payments.csv", type="Text and code",
                        text="amount,currency,status\n640.50,usd,paid\n55.50,USD,refunded\n2,EUR,open")
        options = dict(delegate=agent["id"], attachments=[file["id"]])
        report = self.advance(self.send("/revenue-report", **options))
        self.assertEqual(report["status"], "completed")
        self.assertIn("Net collected 585.00", report["result"])
        self.assertIn("EUR", report["result"])
        pending = self.send("Summarize the rows", skill=skill, **options)
        self.act("skill.set", key=skill, previous=True, enabled=False)
        self.assertEqual(self.advance(pending)["status"], "failed")
        with self.denied(422):
            self.send("/revenue-report", **options)

    def test_delegate_question_approval_restart_receipt_and_review(self):
        a = self.hire()
        job = self.send("/file Example.txt", delegate=a["id"])
        self.assertEqual(job["status"], "queued")
        self.assertEqual(job["delegatedBy"], self.lead["id"])
        self.assertEqual(self.advance(job, 1)["status"], "running")
        self.restart()
        waiting = self.advance(job, 1)
        self.assertEqual(waiting["wait"], "question")
        with self.denied(422):
            self.respond(waiting)
        self.respond(waiting, "answer", text="First version")
        approval = self.advance(job)
        self.assertEqual(approval["wait"], "approval")
        self.assertEqual(self.items("artifact"), [])
        self.restart()
        revised = self.respond(approval, "edit", text="The revision", name="Report.txt")
        with self.denied(409):
            self.respond(approval)
        self.respond(revised)
        self.assertEqual(self.advance(job, 1)["phase"], "apply")
        self.restart()
        done = self.advance(job, 5)
        self.assertEqual(done["status"], "completed")
        self.assertTrue(done["ended"] and done["steps"])
        file = self.get(done["output"])
        self.assertEqual((file["text"], file["maker"], file["job"]), ("The revision", a["id"], job["id"]))
        self.assertEqual(len(self.items("artifact")), 1)
        self.assertEqual(self.send("/today", handoff=done["id"])["handoff"], job["id"])
        memory = self.advance(self.send("/remember Aurora sells bicycle wheels", delegate=a["id"]), 4)
        self.respond(memory)
        item = self.get(self.advance(memory)["output"])
        self.assertEqual(item["state"], "pending")
        self.assertEqual(self.advance(self.send("/search Aurora", delegate=a["id"]))["citations"], [])
        self.act("brain.review", **rev(item), decision="approved")
        result = self.advance(self.send("@Specialist /search Aurora"))
        self.assertEqual(result["citations"][0]["id"], item["id"])

    def test_ordinary_yes_cannot_approve_or_overwrite(self):
        approval = self.advance(self.send("/page Example | First"))
        self.advance(self.send("Yes"))
        self.assertEqual(self.get(approval)["status"], "waiting")
        self.assertFalse(self.items("artifact"))
        self.respond(approval)
        self.assertEqual(self.advance(approval)["status"], "completed")
        duplicate = self.advance(self.send("/page example | Second"))
        self.respond(duplicate)
        result = self.advance(duplicate)
        self.assertEqual(result["status"], "failed")
        self.assertIn("already exists", result["result"])
        self.assertEqual([i["text"] for i in self.items("artifact")], ["First"])

    def test_cancel_denial_retry_and_no_late_effect(self):
        job = self.send("/draft Sample | draft")
        self.act("job.stop", **rev(job))
        retry = self.act("job.retry", id=job["id"])
        self.assertEqual(retry["retryOf"], job["id"])
        wait = self.advance(retry)
        self.assertEqual(self.respond(wait, "deny", text="hold")["status"], "denied")
        with self.denied(409):
            self.respond(wait)
        another = self.advance(self.act("job.retry", id=retry["id"]))
        self.respond(another)
        self.advance(another, 1)
        self.act("job.stop", **rev(another))
        self.assertEqual(self.advance(another)["status"], "cancelled")
        self.assertFalse(self.items("artifact"))

    def test_citation_withdrawn_after_confirmation(self):
        memory = self.act("brain.add", text="Silver wheels have twelve spokes")
        approval = self.advance(self.send("/brief Silver wheels"))
        self.respond(approval)
        self.act("source.toggle", **rev(self.get(memory["source"])), enabled=False)
        self.assertEqual(self.advance(approval)["status"], "failed")
        self.assertFalse(self.items("artifact"))

    def test_room_access_and_loss_while_working(self):
        self.join()
        agent = self.hire(scope="workspace")
        room = self.act("room.save", name="Studio", agents=[agent["id"]], members=[OTHER])
        thread = next(t for t in self.items("thread") if t["room"])
        wait = self.advance(self.send("/draft Shared | Details", thread=thread["id"], actor=OTHER))
        self.assertEqual(wait["wait"], "approval")
        with self.denied():
            self.respond(wait)
        self.act("people.remove", address=OTHER)
        self.assertEqual(self.get(wait)["status"], "cancelled")
        with self.denied(404):
            self.get(room, OTHER)

    def test_queue_and_archive(self):
        a = self.hire()
        first = self.send("/today", delegate=a["id"])
        second = self.send("/today")
        self.worker.tick()
        self.assertEqual(self.get(first)["status"], "running")
        self.assertEqual(self.get(second)["status"], "queued")
        self.act("agent.archive", **rev(a), archived=True)
        self.assertEqual(self.get(first)["status"], "cancelled")
        self.assertEqual(self.advance(second)["status"], "completed")
        with self.denied(422):
            self.send("/today", delegate=a["id"])

    def test_policy_cannot_be_elevated_by_delegation(self):
        a = self.hire(permission="Just do it")
        approval = self.advance(self.send("/page Delegated | Contents", delegate=a["id"]))
        self.assertEqual(approval["status"], "waiting")
        self.act("agent.change", **rev(self.lead), changes=dict(permission="Read only"))
        self.respond(approval)
        self.assertEqual(self.advance(approval)["status"], "failed")
        failed = self.advance(self.send("/page Blocked | Contents", delegate=a["id"]))
        self.assertIn("Read only", failed["result"])
        own = self.act("thread.main", id=a["id"])
        permitted = self.advance(self.send("/draft Local | Ok", thread=own["id"]), 3)
        self.assertEqual(permitted["status"], "completed")
        self.assertEqual(permitted["decision"], "policy")

    def test_model_disconnect_and_cancel(self):
        self.config["models"].append("Ollama · test")
        self.act("agent.change", **rev(self.lead), changes=dict(model="Ollama · test"))
        def fail(_):
            raise ConnectionError
        self.restart(model=fail)
        job = self.advance(self.send("Sample question"))
        future = self.worker._pending[job["id"]][1]
        self.assertIsInstance(future.exception(timeout=2), ConnectionError)
        self.assertEqual(self.advance(job, 1)["status"], "failed")
        stop = Event()
        self.restart(model=lambda _: (stop.wait(3), {}))
        job = self.advance(self.send("Another question"))
        self.act("job.stop", **rev(job))
        stop.set()
        self.assertEqual(self.advance(job)["status"], "cancelled")

    def test_schedule_skips_pending_persists_and_disables_on_archive(self):
        a = self.hire()
        s = self.act("schedule.save", name="Prepare notes", prompt="/draft Notes | Review", agent=a["id"])
        self.worker.tick(s["next"])
        s = self.get(s)
        card = self.advance(s["last"])
        self.assertEqual(card["wait"], "approval")
        self.respond(card, "edit", name="Keep me", text="Changes under review")
        self.restart()
        self.worker.tick(s["next"])
        self.assertEqual(self.get(s)["skipped"], 1)
        self.act("agent.archive", **rev(a), archived=True)
        self.assertFalse(self.get(s)["enabled"])
        self.assertEqual(self.get(s["last"])["status"], "cancelled")

    def test_recurrence_boundaries(self):
        zone = ZoneInfo("America/New_York")
        def next_run(after, **settings):
            params = dict(name="Test", prompt="/today", agent="id", zone=zone.key, **settings)
            upcoming = schedules.upcoming(schedules.Schedule(**params).model_dump(),
                                          datetime.fromisoformat(after).replace(tzinfo=zone).timestamp() * 1000)
            return datetime.fromtimestamp(upcoming / 1000, zone).strftime("%Y-%m-%d %H:%M")
        self.assertEqual(next_run("2026-01-31T08:00", frequency="Monthly", monthDay=31), "2026-02-28 07:00")
        self.assertEqual(next_run("2026-03-08T00:00", at="02:30"), "2026-03-08 03:30")
        self.assertEqual(next_run("2026-11-01T01:40", at="01:30"), "2026-11-02 01:30")
        self.assertEqual(next_run("2026-04-03T08:00", frequency="Weekdays"), "2026-04-06 07:00")

    def test_local_day_occurrences_keep_one_per_wall_time_across_fall_back(self):
        zone = ZoneInfo("America/New_York")
        spec = schedules.Schedule(name="Check", prompt="/today", agent="agent", zone=zone.key,
                                  frequency="Hourly", at="00:15", endHour=23).model_dump()
        day = datetime(2026, 11, 1, tzinfo=zone)
        start = schedules.upcoming(spec, day.timestamp() * 1000)
        spec["next"] = start
        times = schedules.timeline(spec)
        slots = [datetime.fromtimestamp(t / 1000, zone) for t in times]
        self.assertEqual([t.hour for t in slots if t.date() == day.date()], list(range(24)))
        self.assertEqual(times[2] - times[1], 7200000)
        self.assertEqual(times[0], start)
        self.assertEqual(len(times), len(set(times)))
        self.assertEqual(schedules.timeline(dict(spec, frequency="Once")), [start])
        self.assertFalse(schedules.timeline(dict(spec, enabled=False)))
        self.assertFalse(schedules.timeline(dict(spec, next=0)))

    def test_file_conversation_only_human_review_can_create(self):
        self.act("agent.change", **rev(self.lead), changes={"permission": "Just do it"})
        idea = self.advance(self.send("/check-file Field.txt | green"))
        answer = self.advance(self.send("Yes, only if it does not exist."))
        self.assertEqual(answer["replyTo"], idea["id"])
        self.assertFalse(self.items("artifact"))
        self.assertEqual(idea["status"], "completed")
        with self.denied(422):
            self.respond(idea)
        request = self.act("job.review-file", id=idea["id"])
        self.assertEqual(request["id"], self.act("job.review-file", id=idea["id"])["id"])
        waiting = self.advance(request)
        self.assertEqual(waiting["wait"], "approval")
        self.respond(waiting, "deny")
        retry = self.act("job.retry", id=request["id"])
        self.assertEqual(self.advance(retry)["wait"], "approval")
        self.respond(self.get(retry))
        self.act("artifact.create", name="field.TXT", text="existing", type="Text and code")
        self.assertEqual(self.advance(retry)["status"], "failed")
        self.assertEqual([a["text"] for a in self.items("artifact")], ["existing"])
        self.assertEqual(self.advance(self.send("/check-file docs/sample.txt | hello"))["status"], "failed")

    def test_file_review_needs_unchanged_configuration_and_current_permission(self):
        plan = self.advance(self.send('/check-file Field.txt | First line'))
        limited = self.act("agent.change", **rev(self.lead), changes={"permission": "Read only"})
        self.restart()
        self.assertIn("permissions", self.advance(self.send("Yes"))["result"])
        with self.denied(422):
            self.act("job.review-file", id=plan["id"])
        for changes in ({"permission": "Read only"}, {"permission": "Ask me first", "tools": ["Brain"]}):
            limited = self.act("agent.change", **rev(limited), changes=changes)
            idea = self.advance(self.send('Create a file named Handout.txt with "Just text."'))
            self.assertEqual(idea["status"], "completed")
            self.assertIn("cannot create files", idea["result"])
            self.assertIn("permissions", self.advance(self.send("Yes, please."))["result"])
            with self.denied(422):
                self.act("job.review-file", id=idea["id"])
        self.assertFalse(self.items("artifact"))

    def test_room_plan_is_read_only_and_private_until_created(self):
        plan = self.advance(self.send("Set up a room called River"))
        self.assertEqual(plan["roomPlan"], "River")
        self.assertFalse(self.items("room"))
        self.join()
        with self.denied(404):
            self.act("room.save", OTHER, name="Someone else's room", plan=plan["id"],
                     agents=[self.items("agent", OTHER)[0]["id"]])
        args = dict(name="River", plan=plan["id"], agents=[self.lead["id"]])
        room = self.act("room.save", **args)
        self.assertEqual(room["id"], self.items("roomSetup")[0]["target"])
        with self.denied(422):
            self.act("room.save", **args)
        self.assertFalse(self.items("roomSetup", OTHER))

    def test_literal_requests_route_to_review_and_respect_permission_ceiling(self):
        self.act("agent.change", **rev(self.lead), changes={"permission": "Just do it"})
        idea = self.advance(self.send(
            "Please create a new text file named Field.txt in my private Artifacts "
            "containing only “The lake is green.” Ask me before writing. Do not change any other file."))
        self.assertEqual(idea["filePlan"], {"name": "Field.txt", "text": "The lake is green."})
        self.assertEqual(idea["status"], "completed")
        self.assertIsNone(idea["proposal"])
        self.restart()
        self.assertEqual(self.advance(self.send("yes"))["replyTo"], idea["id"])
        self.assertFalse(self.items("artifact"))
        draft = self.advance(self.send('Prepare a draft with the text "Check the map"'))
        self.assertEqual(draft["permission"], "Ask me first")
        self.assertEqual(draft["wait"], "approval")
        self.assertEqual(draft["proposal"]["text"], "Check the map")
        self.respond(draft, "deny")
        self.assertFalse(self.items("artifact"))
        for prompt in [
            'Create a text file named folder/Field.txt with "safe"',
            'Create a file called Private.txt in my Desktop containing "data"',
            'Create a file called Story.txt with "text" and send it to another person.',
            'Create a draft with "first" and "second"',
            'Create a draft with "    "',
        ]:
            answer = self.advance(self.send(prompt))
            self.assertNotIn("filePlan", answer)
            self.assertIsNone(answer["proposal"])
        self.act("agent.change", **rev(self.get(self.lead)), changes={"permission": "Read only"})
        locked = self.advance(self.send('Create a draft with "Contents"'))
        self.assertEqual(locked["status"], "failed")
        self.assertFalse(self.items("artifact"))

    def test_redirect_is_one_off_atomic_and_never_approves_previous_request(self):
        scheduled = self.act("schedule.save", agent=self.lead["id"], name="Daily draft",
                             prompt="/draft First | Draft")
        run = self.act("schedule.run", **rev(scheduled))
        first = self.advance(run["last"])
        with self.denied(422):
            self.act("job.redirect", **rev(first), text=" ")
        self.assertEqual(self.get(first)["status"], "waiting")
        old = self.act("job.redirect", **rev(first), text="/page Instead | Second")
        with self.denied(409):
            self.respond(first)
        self.assertEqual((old["status"], old["decision"]), ("cancelled", "redirected"))
        change = self.advance(old["replacedBy"])
        self.assertEqual((change["revises"], change["wait"], change["schedule"]),
                         (old["id"], "approval", ""))
        self.assertEqual(self.get(run)["prompt"], scheduled["prompt"])
        self.assertFalse(self.items("artifact"))
        self.respond(change)
        self.advance(change)
        self.assertEqual([a["name"] for a in self.items("artifact")], ["Instead"])

    def test_identical_scheduled_approval_is_replaced_once_new_card_is_ready(self):
        item = self.act("schedule.save", agent=self.lead["id"], name="Repeat",
                        prompt="/draft Note | Review")
        self.worker.tick(item["next"])
        first = self.advance(self.get(item)["last"])
        self.restart()
        self.worker.tick(self.get(item)["next"])
        self.assertEqual(self.get(first)["status"], "waiting")
        second = self.advance(self.get(item)["last"])
        self.assertEqual(second["supersedes"], first["id"])
        self.assertEqual(second["wait"], "approval")
        older = self.get(first)
        self.assertEqual((older["decision"], older["replacedBy"]), ("superseded", second["id"]))
        with self.denied(409):
            self.respond(first)
        self.respond(second)
        self.advance(second)
        self.assertEqual(len(self.items("artifact")), 1)

    def test_scheduled_approval_expiry_survives_pause_and_restart_keeps_manual_requests(self):
        from unittest.mock import patch
        item = self.act("schedule.save", agent=self.lead["id"], name="Time limit",
                        prompt="/page Expiry | Needs review")
        run = self.act("schedule.run", **rev(item))
        automatic = self.advance(run["last"])
        manual = self.advance(self.send("/page Current | Notes"))
        self.act("schedule.enable", **rev(run), enabled=False)
        self.restart()
        with patch("app.schedule_review.now", return_value=automatic["askUntil"]), self.denied(422):
            self.respond(automatic)
        self.worker.tick(automatic["askUntil"] - 1)
        self.assertEqual(self.get(automatic)["status"], "waiting")
        self.restart()
        self.worker.tick(automatic["askUntil"])
        ended = self.get(automatic)
        self.assertEqual((ended["decision"], ended["status"]), ("expired", "cancelled"))
        self.assertEqual(self.get(manual)["status"], "waiting")
        self.assertFalse(self.items("artifact"))
