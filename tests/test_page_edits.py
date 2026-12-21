import unittest

from fastapi import HTTPException

from app import page_edits
from app.library import versions
from app.server import snapshot
from tests.base import OTHER, rev
from tests.jobs_base import RunCase

BOARD = ("# Board\n\n## Team\n\nTwo people joined. A third starts later.\n\n"
         "## Revenue\n\nOrders grew. Returns stayed flat.\n\n### Monthly\n\nMarch\n\n"
         "## Operations\n\n- Two sites. One in trial.\n\n"
         "\x60\x60\x60chart\nSite | 4\n\x60\x60\x60")


class DocumentChanges(unittest.TestCase):
    def test_move_a_whole_section_preserving_descendants_lists_and_blocks(self):
        tool, arg = page_edits.literal("Shorter, and put revenue first.")
        changed = page_edits.revise(BOARD, tool, arg)
        self.assertTrue(changed.startswith("# Board\n\n## Revenue\n\nOrders grew.\n\n### Monthly\n\nMarch"))
        self.assertLess(changed.index("Team"), changed.index("Operations"))
        self.assertTrue(changed.endswith(BOARD[BOARD.index("## Operations"):]))
        self.assertNotIn("A third", changed)

    def test_unrecognized_requests_duplicates_and_partial_match_do_not_write(self):
        self.assertIsNone(page_edits.literal("Replace these with those"))
        self.assertIsNone(page_edits.literal("Make a shorter page and send it"))
        self.assertEqual(page_edits.literal('Replace "A" with "B"'), ("replace", "A | B"))
        for tool, arg in (("move-first", "Rev"), ("replace", "Two | Three"), ("append", "")):
            with self.assertRaises(HTTPException):
                page_edits.revise(BOARD, tool, arg)
        with self.assertRaises(HTTPException):
            page_edits.revise("## A\n\n## A", "move-first", "A")


class PageChat(RunCase):
    def make(self, **opts):
        draft = self.advance(self.send("/page Board | " + BOARD, **opts))
        self.respond(draft)
        job = self.advance(draft)
        return job, self.get(job["output"])

    def test_ordinary_followup_revision_edit_undo_history_and_restart(self):
        source, page = self.make()
        proposal = self.advance(self.send("Shorter, and put revenue first"))
        self.assertEqual(proposal["wait"], "approval")
        revised = proposal["proposal"]["text"]
        self.assertIn("Orders grew.", revised)
        self.assertNotIn("Returns", revised)
        with self.denied(422):
            self.respond(proposal, "edit", name="Renamed", text="Other")
        proposal = self.respond(proposal, "edit", name="Board", text=revised + "\n\nNote")
        self.respond(proposal)
        self.restart()
        edit = self.advance(proposal, 4)
        result = self.get(page)
        self.assertEqual(len(self.items("artifact")), 1)
        self.assertEqual(result["text"], revised + "\n\nNote")
        self.assertEqual(result["job"], source["id"])
        self.assertEqual(result["lastEdit"]["job"], edit["id"])
        self.assertEqual(result["lastEdit"]["revision"], page["version"])
        self.assertEqual(edit["output"], page["id"])
        restored = self.act("restore", **rev(result), revision=page["version"])
        self.assertNotIn("lastEdit", restored)
        self.assertEqual(restored["text"], BOARD)
        with self.open() as ctx:
            self.assertEqual([r["values"]["text"] for r in versions(ctx, page["id"])], [result["text"], BOARD])
        with self.denied(409):
            self.act("restore", **rev(result), revision=page["version"])

    def test_page_chat_keeps_agent_and_only_original_prompt_shared_page_keeps_private_chat(self):
        self.join()
        agent = self.hire()
        source, page = self.make(delegate=agent["id"])
        thread = self.act("page.chat", **rev(page))
        self.assertEqual(self.act("page.chat", **rev(page)), thread)
        self.assertEqual(thread["target"], agent["id"])
        self.assertEqual(thread["fork"], [source["id"]])
        shared = self.act("artifact.share", **rev(page), scope="workspace")
        self.assertEqual(self.get(thread)["fork"], [])
        proposal = self.advance(self.send("/append More on Monday.", thread=thread["id"]))
        self.assertIn("everyone", proposal["question"])
        self.respond(proposal)
        updated = self.get(self.advance(proposal)["output"])
        with self.denied(403):
            self.act("page.chat", OTHER, **rev(updated))
        with self.denied(404):
            self.get(thread, OTHER)
        with self.open(OTHER) as ctx:
            self.assertIn("More on Monday.", ctx.get(page["id"])["text"])
            public = next(x for x in snapshot(ctx)["entries"] if x["id"] == page["id"])
            self.assertNotIn("lastEdit", public)
            self.assertFalse(any(public[k] for k in ("thread", "job", "agent", "maker")))
        self.act("agent.archive", **rev(agent), archived=True)
        self.assertEqual(self.act("page.chat", **rev(updated))["target"], agent["id"])
        with self.denied(422):
            self.send("/append After archive.", thread=thread["id"])

    def test_unavailable_creator_before_open_and_linus_fallback_only_for_maker(self):
        agent = self.hire()
        _, page = self.make(delegate=agent["id"])
        restricted = self.act("artifact.create", name="Manual", text="Private", agent=agent["id"])
        self.act("agent.archive", **rev(agent), archived=True)
        chat = self.act("page.chat", **rev(page))
        self.assertEqual(chat["target"], self.lead["id"])
        self.assertFalse(chat["fork"])
        self.assertEqual(self.advance(self.send("/summary", thread=chat["id"]))["status"], "completed")
        with self.denied(422):
            self.act("page.chat", **rev(restricted))

    def test_version_rechecked_for_edits_approval_and_after_queueing(self):
        _, page = self.make()
        t = self.act("page.chat", **rev(page))
        first = self.advance(self.send("/replace March | April", thread=t["id"]))
        self.respond(first)
        changed = self.act("artifact.edit", **rev(page), name="Board", text="Last change")
        self.assertEqual(self.advance(first)["status"], "failed")
        self.assertEqual(self.get(page)["text"], "Last change")
        with self.denied(409):
            self.act("job.retry", id=first["id"])
        second = self.advance(self.send("/append Second line", thread=t["id"]))
        self.act("artifact.share", **rev(changed), scope="workspace")
        with self.denied(409):
            self.respond(second)
        self.assertEqual(self.respond(second, "deny")["status"], "denied")

    def test_stale_client_cannot_send_against_an_unseen_revision(self):
        _, page = self.make()
        thread = self.act("page.chat", **rev(page))
        self.act("artifact.edit", **rev(page), name="Board", text="New version")
        with self.denied(409):
            self.send("/append Later", thread=thread["id"], pageVersion=page["version"])
        self.assertEqual(len(self.items("job")), 1)
        self.assertEqual(self.advance(self.send("/append Later"))["status"], "failed")

    def test_role_permissions_same_thread_required_and_edit_decline(self):
        p = self.act("artifact.create", name="Home", text="North")
        t = self.act("page.chat", **rev(p))
        self.assertEqual(t["target"], self.lead["id"])
        self.assertEqual(self.advance(self.send("/append South"))["status"], "failed")
        with self.denied(422):
            self.send("/summary", thread=t["id"], attachments=[p["id"]])
        a = self.hire()
        with self.denied(422):
            self.send("/summary", thread=t["id"], delegate=a["id"])
        lead = self.act("agent.change", **rev(self.lead), changes={"permission": "Just do it"})
        approval = self.advance(self.send("/revise South", thread=t["id"]), 4)
        self.assertEqual(approval["status"], "waiting")
        self.respond(approval, "deny")
        self.assertEqual(self.get(p)["text"], "North")
        self.act("agent.change", **rev(lead), changes={"permission": "Read only"})
        self.assertEqual(self.advance(self.send("/append East", thread=t["id"]))["status"], "failed")
        self.assertIn("North", self.advance(self.send("/summary", thread=t["id"]))["result"])

    def test_opted_model_rewrite_waits_for_review_and_rechecks_versions_before_result(self):
        _, page = self.make()
        chat = self.act("page.chat", **rev(page))
        calls = []

        def record(payload):
            calls.append(payload)
            return "# A proposal", {"eval_count": 3}

        self.config["models"].append("Ollama · fixture")
        self.restart(model=record)
        self.act("thread.change", **rev(chat), changes={"model": "Ollama · fixture"})
        request = self.advance(self.send("/rewrite Write a heading", thread=chat["id"]))
        self.worker._pending[request["id"]][1].result(timeout=3)
        review = self.advance(request, 1)
        self.assertIn(BOARD, calls[0]["messages"][-1]["content"])
        self.assertIn("entire revised document", calls[0]["messages"][0]["content"])
        self.assertEqual(review["proposal"]["text"], "# A proposal")
        self.assertEqual(review["wait"], "approval")
        self.assertNotIn("claim", review)
        self.assertEqual(self.get(page)["text"], BOARD)
        self.respond(review, "deny")
        next_job = self.advance(self.send("/rewrite Write something else", thread=chat["id"]))
        self.worker._pending[next_job["id"]][1].result(timeout=3)
        self.act("artifact.edit", **rev(page), name="Home", text="Later")
        self.assertEqual(self.advance(next_job, 1)["status"], "failed")
        self.assertEqual(self.get(page)["text"], "Later")
