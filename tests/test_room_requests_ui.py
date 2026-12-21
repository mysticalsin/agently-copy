"""Review real room commands from the normal and floating composers."""

from playwright.sync_api import expect

from tests.base import rev
from tests.ui_base import BrowserCase


class RoomReviews(BrowserCase):
    def setUp(self):
        super().setUp()
        self.seed(dock=True)
        self.analyst = self.server.act(self.wid, "agent.hire", name="Analyst", purpose="Review notes.")
        self.chat = self.p.locator(".conversation")

    def run_request(self, prompt, area=None):
        area = area or self.chat
        box = area.locator(".composer textarea")
        box.fill(prompt)
        box.press("Enter")
        card = area.locator(".turn").last.locator(".request")
        expect(card).to_be_visible()
        expect(card.get_by_role("button", name="Edit", exact=True)).to_have_count(0)
        return card

    def review(self, card, label):
        more = card.get_by_role("button", name="Show all")
        if more.is_visible():
            more.click()
            card = self.dialog
            card.locator("pre").press("End")
        self.click(label, card)

    def test_floating_review_open_first_job_change_and_typed_delete(self):
        self.click("Chat with Linus")
        floating = self.p.locator(".float-chat")
        card = self.run_request("/room Board prep | Linus, Analyst | /today", floating)
        expect(card).to_contain_text("Agents · Linus, Analyst")
        expect(card).to_contain_text("Post this brief as you")
        self.assertFalse(self.entries("room"))
        self.review(card, "Create and post")
        expect(self.chat).to_contain_text("First request · completed")
        self.click("Close floating chat", floating)
        self.click("Open room", self.chat)
        expect(self.p.locator(".heading-agent")).to_have_text("Board prep")
        expect(self.chat.locator(".turn")).to_contain_text("/today")
        self.p.locator(".lead-card").click()
        self.review(self.run_request("/change-room Board prep | lead Analyst | name Deck"), "Apply changes")
        expect(self.p.locator(".roster")).to_contain_text("Deck")
        self.review(self.run_request("/delete-room Deck"), "Delete room…")
        self.fill("name", "Board prep")
        expect(self.dialog.locator("[type=submit]")).to_be_disabled()
        self.click("Keep room", self.dialog)
        self.assertEqual(len(self.entries("room")), 1)
        self.review(self.chat.locator(".request"), "Delete room…")
        self.fill("name", "Deck")
        self.submit()
        expect(self.chat.locator(".turn").last).to_contain_text("Deleted Deck")
        self.p.reload()
        expect(self.chat).to_contain_text("Room unavailable")
        self.assertFalse(self.entries("room"))

    def test_changed_agent_withdraws_approval_then_denial_keeps_room_absent(self):
        card = self.run_request("/room Board | Analyst | /today")
        self.server.act(self.wid, "agent.change", **rev(self.analyst), changes={"title": "Bookkeeper"})
        expect(card).to_contain_text("out of date")
        expect(card.get_by_role("button", name="Create and post")).to_have_count(0)
        self.click("No", card)
        expect(self.chat).to_contain_text("Declined")
        self.assertFalse(self.entries("room"))

    def test_ordinary_question_is_a_plan_and_open_room_uses_current_membership(self):
        room = self.server.act(self.wid, "room.save", name="Board", agents=[self.analyst["id"]])
        box = self.chat.locator(".composer textarea")
        box.fill("Set up a room called Book")
        box.press("Enter")
        expect(self.chat).to_contain_text("Review room")
        expect(self.chat.locator(".request")).to_have_count(0)
        box.fill("/open-room Board")
        box.press("Enter")
        expect(self.chat.locator(".turn").last).to_contain_text("Open room")
        self.server.act(self.wid, "room.delete", **rev(room), name="Board")
        expect(self.chat.locator(".turn").last).to_contain_text("Room unavailable")
        expect(self.chat.locator(".turn").last.get_by_role("button", name="Hand off")).to_have_count(0)
