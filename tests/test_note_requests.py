from app.library import versions
from tests.base import rev, OTHER
from tests.jobs_base import RunCase


class NoteRequests(RunCase):
    def setUp(self):
        super().setUp()
        self.note = self.act("brain.add", title="Venue", text="The Cedar Fair is in the south hall.")

    def test_only_last_citation_can_be_used_and_change_updates_history(self):
        self.assertEqual(self.advance(self.send("That’s wrong, it’s the east hall."))["status"], "failed")
        found = self.advance(self.send("/search Cedar"))
        self.assertEqual(len(found["citations"]), 1)
        target = self.advance(self.send("That’s wrong, it’s the east hall."))
        self.assertEqual(target["wait"], "approval")
        self.assertEqual(target["noteTarget"]["id"], self.note["id"])
        self.assertNotIn("south hall", str(target))
        self.assertEqual(self.advance(self.send("yes"))["status"], "failed")
        self.assertEqual(self.get(self.note)["text"], self.note["text"])
        with self.denied(422):
            self.respond(target, "edit", name="Another title", text="Elsewhere")
        updated = self.respond(target, "edit", name="Personal note", text="Cedar Fair uses the east hall.")
        with self.denied(409):
            self.respond(target)
        self.respond(updated)
        self.restart()
        result = self.advance(updated)
        self.assertEqual(result["output"], self.note["id"])
        self.assertEqual(self.get(self.note)["text"], "Cedar Fair uses the east hall.")
        with self.open() as ctx:
            self.assertEqual(versions(ctx, self.note["id"])[0]["values"]["text"], self.note["text"])
        with self.denied(422):
            self.send("/today", handoff=result["id"])
        self.assertIn("east hall", self.advance(self.send("/search Venue"))["result"])

    def test_deny_and_retry_cannot_retarget_and_no_automatic_or_plain_approval(self):
        self.act("agent.change", **rev(self.lead), changes={"permission": "Just do it"})
        self.advance(self.send("/search Cedar"))
        original = self.advance(self.send("That's wrong, it's the north hall."))
        self.assertEqual(original["status"], "waiting")
        self.respond(original, "deny")
        other = self.act("brain.add", title="Bike shed", text="Iron lock")
        self.advance(self.send("/search Iron"))
        retry = self.advance(self.act("job.retry", id=original["id"]))
        self.assertEqual(retry["noteTarget"], original["noteTarget"])
        self.respond(retry)
        self.assertEqual(self.advance(retry)["status"], "completed")
        self.assertEqual(self.get(other)["text"], "Iron lock")
        forget = self.advance(self.send("forget Venue"))
        self.assertEqual(forget["wait"], "approval")
        for choice in ("answer", "approve", "edit"):
            with self.denied(422):
                self.respond(forget, choice)
        self.assertEqual(self.get(self.note)["text"], "the north hall.")
        self.respond(forget, "forget")
        self.restart()
        self.assertEqual(self.advance(forget)["status"], "completed")
        with self.denied(404):
            self.get(self.note)
        with self.denied(404):
            self.get(self.note["source"])
        with self.open() as ctx:
            self.assertFalse(ctx.many("SELECT * FROM revisions WHERE entry=?", self.note["id"]))

    def test_ambiguous_shared_other_agent_pending_and_unrelated_exchange_stop(self):
        a = self.hire()
        self.act("brain.add", title="Shared", text="Cedar", scope="workspace")
        self.act("brain.add", title="Other", text="Cedar", agent=a["id"])
        self.act("brain.add", title="Hidden", text="Cedar", sourceType="Imported")
        self.act("brain.add", title="venue", text="Cedar")
        for title in ("Venue", "Shared", "Other", "Hidden", "Cedar"):
            self.assertEqual(self.advance(self.send("/forget " + title))["status"], "failed")
        self.advance(self.send("/search Cedar"))
        self.assertEqual(self.advance(self.send("That's wrong, it's one."))["status"], "failed")
        self.advance(self.send("/today"))
        self.assertEqual(self.advance(self.send("That's wrong, it's two."))["status"], "failed")
        self.assertEqual(self.advance(self.send("/forget Other", delegate=a["id"]))["status"], "failed")
        self.assertEqual(len(self.items("knowledge")), 5)

    def test_read_only_and_changed_or_withdrawn_before_answer_or_apply(self):
        lead = self.act("agent.change", **rev(self.lead), changes={"permission": "Read only"})
        self.assertEqual(self.advance(self.send("/forget Venue"))["status"], "failed")
        self.act("agent.change", **rev(lead), changes={"permission": "Ask me first"})
        edit = self.advance(self.send("/correct Venue"))
        self.assertEqual(edit["wait"], "question")
        self.respond(edit, "answer", text="New venue")
        approval = self.advance(edit)
        self.assertEqual(approval["wait"], "approval")
        src = self.get(self.note["source"])
        src = self.act("source.toggle", **rev(src), enabled=False)
        src = self.act("source.toggle", **rev(src), enabled=True)
        with self.denied(409):
            self.respond(approval)
        self.act("job.stop", **rev(approval))
        deleted = self.advance(self.send("/forget Venue"))
        self.respond(deleted, "forget")
        self.act("brain.edit", **rev(self.note), title="Venue", text="From another window")
        self.assertEqual(self.advance(deleted)["status"], "failed")
        self.assertEqual(self.get(self.note)["text"], "From another window")

    def test_cross_member_decision_forbidden_inferred_requires_another_review(self):
        self.join()
        job = self.advance(self.send("/remember Bicycle workshop"))
        self.respond(job)
        item = self.get(self.advance(job)["output"])
        self.act("brain.review", **rev(item), decision="approved")
        change = self.advance(self.send("/correct Bicycle workshop | Garden workshop"))
        with self.denied(404):
            self.act("job.respond", OTHER, **rev(change), choice="approve")
        self.respond(change)
        edited = self.get(self.advance(change)["output"])
        self.assertEqual((edited["title"], edited["text"], edited["state"]),
                         ("Garden workshop", "Garden workshop", "pending"))
        self.assertFalse(self.advance(self.send("/search Garden"))["citations"])
