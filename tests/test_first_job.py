"""Post-hire prompts stay private and never grant access or submit a job."""

from playwright.sync_api import expect

from app.catalog import SPECIALISTS
from tests.base import OTHER, rev
from tests.jobs_base import RunCase
from tests.ui_base import BrowserCase


class StartingJob(RunCase):
    def test_all_templates_offer_a_private_task_without_prompting_a_run(self):
        self.join()
        for spec in SPECIALISTS:
            a = self.act("catalog.hire", template=spec["name"])
            stages = ["apps"] if spec["apps"] else []
            for stage in stages + ["schedule", "checks"]:
                self.assertEqual(stage, a["setup"])
                a = self.act("agent.setup", **rev(a), stage=stage, tools=a["tools"])
            thread = next(t for t in self.items("thread") if t["target"] == a["id"])
            self.assertEqual(spec["name"], thread["firstJob"])
            self.assertEqual("private", thread["scope"])
            self.assertFalse(any(t.get("firstJob") for t in self.items("thread", OTHER)))
        self.assertFalse(self.items("job"))
        self.assertFalse(self.items("schedule"))
        last = self.get(a)
        self.act("thread.dismiss-first-job", **rev(thread))
        self.assertEqual(last, self.get(a))
        self.assertNotIn("firstJob", self.get(thread))
        with self.denied(409):
            self.act("thread.dismiss-first-job", **rev(thread))

    def test_rejection_keeps_offer_and_submission_consumes_it_once(self):
        agent = self.act("catalog.hire", template="Company writer")
        for stage in ("schedule", "checks"):
            agent = self.act("agent.setup", stage=stage, tools=["Brain"], **rev(agent))
        thread = next(t for t in self.items("thread") if t["target"] == agent["id"])
        with self.denied(422):
            self.send("/summary", thread=thread["id"], attachments=["a", "a"])
        self.assertIn("firstJob", self.get(thread))
        job = self.send("/search voice", thread=thread["id"])
        self.assertNotIn("firstJob", self.get(thread))
        self.assertEqual(self.advance(job)["status"], "completed")
        self.assertEqual(len(self.items("job")), 1)


class StarterUI(BrowserCase):
    def start(self, name):
        self.seed("marketplace")
        self.click("Agents", self.p.locator(".market-toolbar"))
        self.p.get_by_role("searchbox").fill(name)
        self.click("Add agent")
        self.card = self.p.locator(".first-job")
        self.chat = self.p.locator(".conversation .composer textarea")

    def test_modify_review_restart_and_cancel_first_writer_draft(self):
        self.start("Company writer")
        self.click("Not now")
        self.click("Finish setup")
        expect(self.chat).to_have_value("/draft First article")
        expect(self.chat).to_be_focused()
        self.assertFalse(self.entries("job"))
        self.chat.fill("/draft Notes | Bring the printed agenda.")
        self.server.stop()
        self.server.start()
        self.p.reload()
        expect(self.card).to_be_visible()
        expect(self.chat).to_have_value("/draft Notes | Bring the printed agenda.")
        self.chat.press("Enter")
        expect(self.card).to_have_count(0)
        expect(self.p.locator(".request")).to_contain_text("Bring the printed agenda.")
        self.click("No", self.p.locator(".request"))
        expect(self.p.locator(".request")).to_have_count(0)
        self.assertFalse(self.entries("artifact"))
        self.assertEqual(len(self.entries("job")), 1)

    def test_missing_provider_skips_prefill_and_keeps_user_message(self):
        self.start("Meeting prep")
        self.click("Later")
        self.click("Not now")
        self.click("Finish setup")
        expect(self.card).to_contain_text("Google Calendar")
        expect(self.chat).to_have_value("")
        self.click("Use prompt")
        expect(self.chat).to_have_value("/summary attendees meeting agenda deal status open questions")
        self.chat.fill("Keep these notes")
        self.click("Use prompt")
        expect(self.chat).to_have_value("Keep these notes")
        self.click("Dismiss", self.card)
        expect(self.card).to_have_count(0)
        self.p.reload()
        expect(self.chat).to_have_value("Keep these notes")
        expect(self.card).to_have_count(0)
        self.assertFalse(self.entries("job"))

    def test_never_overwrite_draft_at_finish_or_suggest_unavailable_tools(self):
        self.start("Company writer")
        self.click("Not now")
        self.chat.fill("Unsent")
        self.p.locator(".setup-card input[value=Drafts]").uncheck()
        self.click("Finish setup")
        expect(self.card).to_contain_text("Drafts are off")
        expect(self.chat).to_have_value("Unsent")
        self.chat.fill("")
        self.click("Use prompt", self.card)
        expect(self.chat).to_have_value("/summary voice examples")
        self.assertFalse(self.entries("job"))
