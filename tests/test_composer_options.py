"""Choose recipients and assigned skills without sending a request on selection."""

from playwright.sync_api import expect

from tests.base import rev
from tests.ui_base import BrowserCase


class Completions(BrowserCase):
    def setUp(self):
        super().setUp()
        self.seed(dock=True)
        self.lead = self.entries("agent")[0]
        self.act("skill.set", key="Revenue report", enabled=True, previous=False)
        self.analyst = self.act("agent.hire", name="Revenue analyst", title="Accounting",
                                purpose="Prepare a revenue report.", skills=["Revenue report"])
        self.outside = self.act("agent.hire", name="Editor", purpose="Compare drafts.")
        expect(self.p.locator(".roster")).to_contain_text("Revenue analyst")
        self.chat = self.p.locator(".conversation")
        self.box = self.chat.locator(".composer textarea")
        self.picker = self.p.get_by_role("listbox")

    def act(self, op, **args):
        return self.server.act(self.wid, op, **args)

    def room(self):
        room = self.act("room.save", name="Finance", agents=[self.lead["id"], self.analyst["id"]])
        self.p.locator(".roster-row").filter(has_text=room["name"]).click()
        expect(self.chat).to_have_accessible_name("Finance")
        return room

    def test_room_recipient_then_keyboard_skill_with_real_attachment(self):
        self.room()
        self.box.fill("@")
        expect(self.picker).to_have_accessible_name("Choose a recipient")
        expect(self.picker.get_by_role("option")).to_have_count(2)
        expect(self.picker).not_to_contain_text("Editor")
        self.box.fill("@revenue")
        self.box.press("ArrowDown")
        expect(self.box).to_have_attribute("aria-activedescendant", "chat-option-0")
        expect(self.picker.get_by_role("option", selected=True)).to_contain_text("Revenue analyst")
        self.box.press("Enter")
        expect(self.box).to_have_value("")
        expect(self.box).to_be_focused()
        expect(self.chat.locator(".chips")).to_contain_text("Revenue analyst")
        self.box.fill("/revenue")
        self.box.press("ArrowUp")
        self.box.press("Tab")
        expect(self.box).to_have_value("/revenue-report ")
        expect(self.chat.locator(".chips")).to_contain_text("Revenue report")
        self.assertFalse(self.entries("job"))
        self.click("Add to message")
        with self.p.expect_file_chooser() as picker:
            self.choose("Attach files")
        picker.value.set_files({"name": "payments.csv", "mimeType": "text/csv",
                                "buffer": b"amount,currency,status\n88,USD,paid\n14,USD,refunded"})
        expect(self.chat.locator(".chips")).to_contain_text("payments.csv")
        self.box.press("Enter")
        expect(self.chat.locator(".response")).to_contain_text("Net collected 74")
        result = self.entries("job")[0]
        self.assertEqual(result["skill"], "Revenue report")
        self.assertEqual(result["agent"], self.analyst["id"])
        self.assertEqual(result["delegatedBy"], self.lead["id"])

    def test_escape_preserves_popup_chat_and_named_command_survives_reload(self):
        self.click("Chat with Linus")
        floating = self.p.locator(".float-chat")
        box = floating.locator("textarea")
        box.fill("/tod")
        expect(self.picker).to_contain_text("/today")
        box.press("Escape")
        expect(floating).to_be_visible()
        expect(box).to_be_focused()
        expect(box).to_have_value("/tod")
        expect(self.picker).to_have_count(0)
        box.fill("@rev")
        self.picker.get_by_role("option").click()
        expect(box).to_be_focused()
        box.fill("/rev")
        self.picker.get_by_role("option").click()
        expect(box).to_have_value("/revenue-report ")
        expect(self.box).to_have_value("/revenue-report ")
        self.p.reload()
        expect(self.box).to_have_value("/revenue-report ")
        self.click("Revenue report", self.chat.locator(".chips"))
        expect(self.box).to_be_empty()
        self.box.fill("/today")
        self.box.press("Enter")
        expect(self.chat.locator(".response")).to_contain_text("completed today")
        self.assertEqual(self.entries("job")[0]["agent"], self.analyst["id"])

    def test_revocation_while_focused_clears_the_option_without_submitting(self):
        room = self.room()
        self.box.fill("@rev")
        self.box.press("ArrowDown")
        expect(self.picker).to_have_count(1)
        self.act("room.save", **rev(room), name=room["name"], agents=[self.lead["id"]])
        expect(self.picker).to_have_count(0)
        expect(self.box).to_be_focused()
        expect(self.box).to_have_value("@rev")
        self.box.fill("")
        self.p.locator(".roster-row").filter(has_text="Revenue analyst").click()
        self.box.fill("/reven")
        expect(self.picker).to_contain_text("Revenue report")
        self.act("skill.set", key="Revenue report", enabled=False, previous=True)
        expect(self.picker).to_have_count(0)
        self.assertFalse(self.entries("job"))
