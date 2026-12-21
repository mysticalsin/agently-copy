"""All decisions run against a disposable database and actual local worker."""

from playwright.sync_api import expect

from tests.base import rev
from tests.ui_base import BrowserCase


class Decisions(BrowserCase):
    def start(self, text):
        sender = self.p.locator(".conversation .composer textarea")
        sender.fill(text)
        sender.press("Enter")
        card = self.p.locator(".conversation .turn").last.locator(".request")
        expect(card).to_be_visible()
        return card

    def test_read_full_proposal_after_edit_keyboard_review_and_stale_window(self):
        self.seed()
        p = self.p
        body = "\n".join(f"Station {i}: safe" for i in range(80))
        card = self.start("/file Notes.txt | " + body)
        show = card.get_by_role("button", name="Show all")
        expect(show).to_be_visible()
        self.assertNotIn("Save file", card.aria_snapshot())
        show.press("Control+Enter")
        contents = self.dialog.locator("pre")
        expect(contents).to_be_focused()
        expect(contents).to_contain_text("Station 79: safe")
        save = self.dialog.get_by_role("button", name="Save file")
        expect(save).to_be_disabled()
        contents.press("Control+Enter")
        self.assertFalse(self.entries("artifact"))
        contents.press("End")
        expect(save).to_be_enabled()
        # The other window updates the proposal after the user has read it.
        # The earlier window must drop its approval state.
        [job] = self.entries("job")
        self.server.act(self.wid, "job.respond", **rev(job), choice="edit",
                        name="Revised.txt", text="Correction\n" + body)
        expect(self.dialog).to_have_count(0)
        expect(card).to_contain_text("Revised.txt")
        show.click()
        expect(save).to_be_disabled()
        expect(contents).to_be_focused()
        contents.press("End")
        expect(save).to_be_enabled()
        contents.press("Control+Enter")
        expect(p.locator(".turn .response")).to_contain_text("Saved Revised.txt")
        [item] = self.entries("artifact")
        text = self.server.api.get(f'w/{self.wid}/files/{item["id"]}').text
        self.assertEqual(text, "Correction\n" + body)

    def test_redirect_cancel_and_keyboard_deny_across_floating_dock(self):
        self.seed(dock=True)
        p = self.p
        card = self.start("/draft Hiking | Head out")
        self.click("More options for this request", card)
        self.choose("What’s allowed in this chat")
        expect(self.dialog).to_contain_text("Ask me first")
        p.keyboard.press("Escape")
        self.click("More options for this request", card)
        self.choose("Tell the agent what to do instead")
        reply = card.get_by_role("textbox", name="What should Linus do instead?")
        expect(reply).to_be_focused()
        reply.fill("Please change this")
        self.server.act(self.wid, "agent.hire", name="Day trip", purpose="Plan local day trips")
        expect(p.locator(".roster-row")).to_contain_text("Day trip")
        expect(reply).to_have_value("Please change this")
        reply.press("Escape")
        expect(reply).to_have_count(0)
        expect(card.get_by_role("button", name="More options for this request")).to_be_focused()
        self.click("More options for this request", card)
        self.choose("Tell the agent what to do instead")
        reply.fill("/page New plan | Take water")
        reply.press("Enter")
        expect(p.locator(".conversation .response")).to_contain_text("Replaced")
        expect(card).to_contain_text("Take water")
        self.click("Chat with Linus")
        dock = p.locator(".float-chat")
        expect(dock.locator(".request")).to_contain_text("Take water")
        dock.get_by_role("button", name="No", exact=True).press("Escape")
        expect(dock.locator(".response").last).to_contain_text("Declined")
        expect(p.locator(".conversation .response").last).to_contain_text("Declined")
        self.assertFalse(self.entries("artifact"))
        self.assertEqual([a["decision"] for a in self.entries("job")], ["redirected", "denied"])

    def test_schedule_question_and_approval_in_place_match_receipt(self):
        self.seed("canvas")
        p = self.p
        lead = self.entries("agent")[0]
        item = self.server.act(self.wid, "schedule.save", name="Morning journal",
                               agent=lead["id"], prompt="/page Journal")
        self.server.act(self.wid, "schedule.run", **rev(item))
        needs = p.locator('[data-widget="Needs you"] .ticket')
        expect(needs).to_contain_text("What text")
        needs.click()
        expect(self.dialog).to_have_accessible_name("Morning journal")
        expect(self.dialog.get_by_role("region", name="Question")).to_be_focused()
        self.click("Answer", self.dialog)
        self.fill("text", "Clear skies today")
        self.submit()
        expect(needs).to_contain_text("Save Journal?")
        p.locator('[data-widget="Schedules"] .ticket').click()
        expect(self.dialog).to_contain_text("Only you")
        expect(self.dialog).to_contain_text("Expires")
        expect(self.dialog.get_by_role("button", name="Run now", exact=True)).to_be_enabled()
        expect(self.dialog.get_by_role("region", name="Approval required")).to_contain_text("Clear skies today")
        self.click("Save page", self.dialog)
        expect(self.dialog).to_have_count(0)
        expect(needs).to_have_count(0)
        expect(p.locator(".canvas-body")).to_be_visible()
        p.locator('[data-widget="Handled"] .ticket').click()
        expect(self.dialog).to_contain_text("Approved by the requester")
        expect(self.dialog).to_contain_text("Saved Journal")
        [output] = self.entries("artifact")
        [run] = self.entries("job")
        self.assertEqual((output["job"], run["schedule"]), (run["id"], item["id"]))
