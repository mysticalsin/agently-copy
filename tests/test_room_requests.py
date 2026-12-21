"""Room approval cards authorize a single, exact room mutation."""

from unittest.mock import patch

from tests.base import ADMIN, OTHER, OWNER, rev
from tests.jobs_base import RunCase


class Requests(RunCase):
    def ask(self, text, **kwargs):
        card = self.advance(self.send(text, **kwargs))
        self.assertEqual(card["status"], "waiting", card["result"])
        self.assertEqual(card["wait"], "approval")
        return card

    def test_review_create_restart_post_as_requester_and_independent_brief_decision(self):
        self.hire("Analyst", permission="Just do it")
        prompt = "/room Board prep | Analyst, Linus | /page Findings | First draft"
        card = self.ask(prompt)
        self.assertFalse(self.items("room"))
        self.assertIn("Lead · Analyst", card["proposal"]["text"])
        self.assertIn("First draft", card["proposal"]["text"])
        with self.denied(422):
            self.respond(card, choice="edit", name="Second", text="Something else")
        with self.denied(422):
            self.respond(card, choice="answer", text="Yes")
        self.respond(card, "deny")
        self.assertFalse(self.items("room"))
        retry = self.advance(self.act("job.retry", id=card["id"]))
        approved = self.respond(retry)
        self.restart()
        result = self.advance(approved)
        self.assertEqual(result["status"], "completed")
        room = self.get(result["roomLink"])
        self.assertEqual(room["name"], "Board prep")
        self.assertEqual(room["goal"], "/page Findings | First draft")
        first = self.advance(self.get(result["briefJob"]))
        self.assertEqual(first["owner"], OWNER)
        self.assertEqual(first["room"], room["id"])
        self.assertEqual(first["agent"], room["lead"])
        self.assertEqual(first["status"], "waiting")
        self.assertFalse(self.items("artifact"))
        self.advance(self.respond(first))
        self.assertEqual(self.items("artifact")[0]["room"], room["id"])
        with self.denied(409):
            self.respond(retry)
        self.assertEqual(len(self.items("room")), 1)
        self.assertEqual(self.advance(self.send(prompt))["status"], "failed")

    def test_natural_phrases_select_only_unique_visible_names_and_show_an_open_link(self):
        self.hire("Marketing")
        self.hire("Research")
        card = self.ask("Get marketing and research on the launch plan")
        self.assertEqual(card["proposal"]["name"], "Launch plan")
        self.assertIn("Linus, Marketing, Research", card["proposal"]["text"])
        result = self.advance(self.respond(card))
        link = self.advance(self.send("Open room Launch plan"))
        self.assertEqual(link["roomLink"], result["roomLink"])
        with self.denied(422):
            self.send("Other topic", handoff=link["id"])
        missing = self.advance(self.send("Get marketing and payments on the launch plan two"))
        self.assertEqual(missing["status"], "failed")

    def test_review_links_stale_before_or_after_consent_and_atomic_post_failure(self):
        analyst = self.hire("Analyst")
        prompt = "/room Board prep | Analyst | /today"
        card = self.ask(prompt)
        analyst = self.act("agent.change", **rev(analyst), changes={"title": "One"})
        with self.denied(409):
            self.respond(card)
        self.respond(card, "deny")
        previous = self.ask(prompt)
        approved = self.respond(previous)
        self.act("agent.change", **rev(analyst), changes={"title": "Two"})
        self.assertEqual(self.advance(approved)["status"], "failed")
        self.assertFalse(self.items("room"))
        approved = self.respond(self.ask(prompt))
        with self.assertLogs("agently.worker", level="ERROR"), patch(
                "app.room_requests.submit", side_effect=ValueError("Interrupted before posting")):
            self.assertEqual(self.advance(approved)["status"], "failed")
        self.assertFalse(self.items("room"))
        self.assertFalse([i for i in self.items("thread") if i["room"]])

    def test_owner_scoped_changes_keep_unchanged_fields_and_prevent_implicit_grants(self):
        research = self.hire("Research", scope="workspace")
        scout = self.hire("Scout", scope="workspace")
        room = self.act("room.save", name="Launch", agents=[research["id"]], rules="Preserve these")
        for invalid in ("remove Research | add Scout", "access Just do it", "add Unknown",
                        "lead Scout", "remove Research", "location Cloud", "name Twice | name Again"):
            self.assertEqual(self.advance(self.send("/change-room Launch | "+invalid))["status"], "failed", invalid)
        card = self.ask("Make Scout the lead of the Launch room and add Scout")
        approved = self.respond(card)
        changed = self.advance(approved)
        self.assertEqual(changed["status"], "completed", changed)
        self.assertEqual(self.get(room)["lead"], scout["id"])
        self.assertEqual(self.get(room)["rules"], "Preserve these")
        more = self.ask("/change-room Launch | name North | location Local | access Read only | goal Ship in June")
        self.advance(self.respond(more))
        final = self.get(room)
        self.assertEqual((final["name"], final["location"], final["permission"], final["goal"]),
                         ("North", "Local", "Read only", "Ship in June"))
        self.assertEqual(final["rules"], "Preserve these")

    def test_member_can_rename_and_add_a_workspace_agent_but_cannot_override_lead_or_scope(self):
        self.join()
        leader = self.hire("Reviewer", scope="workspace")
        scout = self.hire("Scout", scope="workspace")
        room = self.act("room.save", name="Draft", agents=[leader["id"]], members=[OTHER], goal="Collect notes")
        thread = next(t["id"] for t in self.items("thread") if t["room"] == room["id"])
        for cmd in ("private", "goal Change", "lead Reviewer", "access Read only", "remove Reviewer"):
            req = self.advance(self.send("/change-room this | " + cmd, actor=OTHER, thread=thread))
            self.assertEqual(req["status"], "failed", cmd)
        card = self.ask("/change-room this | name Board | add Scout", actor=OTHER, thread=thread)
        with self.denied():
            self.respond(card)
        queued = self.act("job.respond", OTHER, **rev(card), choice="approve")
        finished = self.advance(queued)
        self.assertEqual(finished["status"], "completed", finished["result"])
        updated = self.get(room)
        self.assertIn(scout["id"], updated["agents"])
        self.assertEqual(updated["name"], "Board")
        self.assertEqual(updated["owner"], OWNER)
        with self.denied():
            self.act("room.save", OTHER, **rev(updated), name="Bypass", agents=updated["agents"])
        for prompt in ("/open-room Hidden", "/change-room Other | name Wrong", "/delete-room Board",
                       "/room Another | Reviewer | /today"):
            forbidden = self.advance(self.send(prompt, thread=thread))
            self.assertEqual(forbidden["status"], "failed")
        turn = self.advance(self.send("@Scout /change-room this | name Test", thread=thread))
        self.assertEqual(turn["status"], "failed")

    def test_sharing_requires_eligible_agents_current_history_and_same_policy(self):
        self.join()
        self.join(ADMIN)
        leader = self.hire("Reviewer", scope="workspace")
        room = self.act("room.save", name="Notes", agents=[leader["id"]], goal="No changes")
        prompt = "/change-room Notes | share | invite " + OTHER
        plan = self.ask(prompt)
        self.act("room.assign", **rev(room), assignee=OWNER, title="New history")
        with self.denied(409):
            self.respond(plan)
        self.respond(plan, "deny")
        self.advance(self.respond(self.ask(prompt)))
        self.assertEqual(self.get(room, OTHER)["members"], [OTHER])
        add = self.ask("/change-room Notes | invite " + ADMIN)
        approved = self.respond(add)
        self.act("people.remove", address=ADMIN)
        self.assertEqual(self.advance(approved)["status"], "failed")
        self.assertEqual(self.get(room)["members"], [OTHER])
        back = self.ask("/change-room Notes | private")
        self.advance(self.respond(back))
        with self.denied(404):
            self.get(room, OTHER)

    def test_no_agent_addition_to_full_access_and_no_request_from_schedule(self):
        self.hire("Scout")
        self.act("room.save", name="Unsafe", agents=[self.lead["id"]], permission="Just do it")
        for changes in ("add Scout", "access Ask me first | add Scout"):
            denial = self.advance(self.send("/change-room Unsafe | " + changes))
            self.assertEqual(denial["status"], "failed")
        from app.jobs import Send, submit
        with self.open() as ctx:
            action = submit(ctx, Send(thread=self.main["id"], prompt="/delete-room Unsafe"), schedule="periodic")
        self.assertEqual(self.advance(action)["status"], "failed")
        self.assertTrue(self.items("room"))

    def test_delete_separate_typed_consent_stale_scope_and_exactly_once(self):
        room = self.act("room.save", name="Monthly", agents=[self.lead["id"]])
        task = self.act("room.assign", **rev(room), title="Check totals", assignee=OWNER)
        review = self.ask("/delete-room Monthly")
        self.assertIn("cannot undo", review["proposal"]["text"])
        with self.denied(422):
            self.respond(review)
        with self.denied(422):
            self.respond(review, "delete-room", name="Other")
        queued = self.respond(review, "delete-room", name="Monthly")
        self.act("room.task", **rev(task), operation="complete", note="OK")
        self.assertEqual(self.advance(queued)["status"], "failed")
        self.assertTrue(self.items("room"))
        again = self.advance(self.act("job.retry", id=review["id"]))
        removed = self.advance(self.respond(again, "delete-room", name="Monthly"))
        self.assertEqual(removed["status"], "completed")
        self.assertFalse(self.items("roomTask"))
        self.assertFalse(self.items("room"))
        self.assertEqual(self.advance(self.send("/open-room Monthly"))["status"], "failed")
