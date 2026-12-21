"""Triage from the widget, personal chat, notch and a reviewed Brain note."""

from playwright.sync_api import expect

from tests.base import rev
from tests.ui_base import BrowserCase


class TodoScreens(BrowserCase):
    def setUp(self):
        super().setUp()
        self.seed("canvas", notch=True)
        self.card = self.p.locator(".conversation .todo-card")

    def option(self, name):
        self.click("Needs you options")
        self.choose(name)

    def create(self, title="Review the plan"):
        self.option("Add a to-do")
        self.fill("title", title)
        self.fill("text", "Verify the trail map.")
        self.submit()
        expect(self.dialog).to_have_count(0)
        expect(self.p.locator(".todo-ticket").filter(has_text=title)).to_be_visible()

    def test_remind_restore_restart_notch_and_clear_preserves_decisions(self):
        p = self.p
        self.create()
        p.locator(".todo-ticket").get_by_role("button", name="To-do options").press("Enter")
        self.choose("Remind me tomorrow")
        expect(p.locator(".todo-ticket")).to_have_count(0)
        self.option("How it ranks")
        self.click("Filtered, snoozed and handled", self.dialog)
        expect(self.dialog).to_contain_text("Snoozed until")
        self.click("Restore", self.dialog)
        expect(self.dialog.locator(".todo-ticket")).to_have_count(0)
        p.keyboard.press("Escape")
        p.keyboard.press("Alt+Space")
        expect(p.locator(".notch-row")).to_contain_text("Review the plan")
        self.click("Review", p.locator(".notch-row"))
        expect(self.card).to_be_focused()
        self.click("Mark done", self.card)
        expect(self.card).to_contain_text("Done")
        self.server.stop()
        expect(p.locator(".top")).to_contain_text("Offline")
        self.server.start()
        expect(p.locator(".top")).not_to_contain_text("Offline")
        p.reload()
        self.click("Restore", self.card)
        expect(self.card).to_contain_text("Mark done")
        self.click("Canvas")
        self.create("Review updated plan")
        thread = self.entries("thread")[0]
        self.server.act(self.wid, "job.send", thread=thread["id"], prompt="/page Checklist")
        expect(p.locator(".attention-tickets")).to_contain_text("What text")
        self.option("Clear all")
        expect(self.dialog).to_contain_text("Dismiss these 2")
        self.submit()
        expect(p.locator(".todo-ticket")).to_have_count(0)
        expect(p.locator(".attention-tickets")).to_contain_text("What text")
        self.option("All")
        self.click("Deferred", self.dialog)
        expect(self.dialog.locator(".todo-ticket")).to_have_count(2)
        self.assertEqual(self.entries("job")[0]["wait"], "question")

    def test_delegate_to_linus_review_retry_after_denial_and_finish(self):
        self.create()
        self.click("To-do options")
        self.choose("Delegate with instructions")
        self.fill("instructions", "/page Map review")
        self.submit()
        p = self.p
        question = p.get_by_role("region", name="Approval required")
        expect(question).to_contain_text("Verify the trail map")
        self.click("No", question)
        expect(self.card).to_contain_text("Mark done")
        self.assertEqual(self.entries("artifact"), [])
        self.click("Retry")
        expect(question).to_contain_text("Verify the trail map")
        question.locator("[data-cmd=approve]").click()
        expect(self.card).to_contain_text("Linus · completed")
        page = self.entries("artifact")[0]
        self.assertEqual(page["name"], "Map review")
        self.assertEqual(self.server.api.get(f"w/{self.wid}/files/{page['id']}").raise_for_status().text,
                         "Review the plan\nVerify the trail map.")
        self.click("Restore", self.card)
        self.click("Mark done", self.card)
        expect(self.card).to_contain_text("Done")

    def test_search_refresh_tracks_source_addition_and_revocation(self):
        p = self.p
        p.keyboard.press("Control+k")
        search = self.dialog.locator("input")
        search.fill("Workshop")
        hit = self.dialog.get_by_role("button", name="Workshop findings", exact=True)
        expect(hit).to_have_count(0)
        self.server.act(self.wid, "brain.add", title="Workshop findings", text="Confirm dates.")
        expect(hit).to_be_visible()
        hit.focus()
        self.server.act(self.wid, "brain.add", title="Workshop agenda", text="Prepare report.")
        expect(self.dialog).to_contain_text("Workshop agenda")
        expect(hit).to_be_focused()
        self.server.act(self.wid, "source.toggle", **rev(self.entries("source")[0]), enabled=False)
        expect(hit).to_have_count(0)
        expect(search).to_be_focused()
        expect(search).to_have_value("Workshop")

    def test_track_promise_follow_up_unsent_revoke_and_return_to_source(self):
        p = self.p
        note = self.server.act(self.wid, "brain.add", title="Workshop agreement", text="We expect a report.")
        p.goto(self.server.url+"#agents")
        p.locator(".conversation .composer textarea").wait_for()
        p.keyboard.press("Control+k")
        self.dialog.locator("input").fill("Workshop agreement")
        self.click("Workshop agreement", self.dialog)
        self.click("Track a promise", self.dialog)
        self.dialog.locator("[name=type]").select_option("theirs")
        self.fill("title", "Check workshop results")
        self.fill("due", "2000-01-04")
        self.submit()
        expect(self.card).to_contain_text("A promise to you is past due")
        self.click("Canvas")
        self.p.locator(".todo-ticket .task-open").click()
        self.click("Follow up", self.card)
        expect(self.dialog.locator("textarea")).to_have_value(
            "Hello,\n\nI’m following up on “Check workshop results”, due 2000-01-04. "
            "Could you share an update and let me know when to expect it?\n\nThank you")
        source = self.entries("source")[0]
        disabled = self.server.act(self.wid, "source.toggle", **rev(source), enabled=False)
        expect(self.dialog).to_have_count(0)
        expect(self.card).to_contain_text("Source changed")
        self.assertEqual(self.entries("job"), [])
        self.server.act(self.wid, "source.toggle", **rev(disabled), enabled=True)
        self.click("Follow up", self.card)
        self.fill("to", "team@example.invalid")
        self.fill("text", "Please send the workshop update when ready.")
        self.submit()
        expect(p.locator(".turn")).to_contain_text("Please send the workshop update")
        self.assertEqual(self.entries("job")[0]["wait"], "draft")
        self.assertEqual(self.entries("artifact"), [])
        self.click("Not a promise", self.card)
        expect(p.locator(".request")).to_contain_text("This promise changed")
        expect(p.locator(".request [data-cmd=approve]")).to_have_count(0)
        self.click(note["title"], self.card)
        expect(self.dialog.locator(".promise-record")).to_contain_text("Not a promise")
        self.assertEqual(self.entries("knowledge")[0]["text"], "We expect a report.")
