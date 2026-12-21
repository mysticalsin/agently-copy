"""Shortcut guide entry points. The command list is role-aware and live."""

from playwright.sync_api import expect

from tests.base import OTHER
from tests.ui_base import BrowserCase


class Palette(BrowserCase):
    def palette(self, query):
        self.p.keyboard.press("Control+k")
        box = self.dialog.get_by_role("searchbox", name="Search or ask Linus")
        expect(box).to_be_focused()
        box.fill(query)
        return box

    def select(self, query):
        box = self.palette(query)
        matches = self.dialog.locator(".matches button")
        expect(matches).to_have_count(2)
        expect(matches.first).to_contain_text("Ask Linus about")
        box.press("ArrowDown")
        self.p.keyboard.press("ArrowDown")
        expect(matches.last).to_be_focused()
        self.p.keyboard.press("Enter")

    def test_keyboard_actions_and_offline_voice_destination(self):
        self.seed("canvas")
        p = self.p
        for term, field in (("new agent", "purpose"), ("new room", "name"), ("invite people", "address")):
            self.select(term)
            expect(self.dialog.locator(f'[name={field}]')).to_be_focused()
            p.keyboard.press("Escape")
        self.select("billing")
        expect(p.locator(".settings-page")).to_contain_text("Billing")
        self.select("talk to linus")
        expect(p.locator(".settings-page")).to_contain_text("Hey Linus")
        expect(p.locator(".settings-page")).to_contain_text("Unavailable")
        self.assertFalse(self.entries("job"))
        self.assertFalse(self.server.get("w/" + self.wid)["invitations"])

    def test_ask_handles_repeated_enter_and_keeps_unsent_message(self):
        self.seed()
        self.p.locator(".composer textarea").fill("Private scratch work")
        box = self.palette("/today")
        expect(self.dialog.get_by_role("status")).to_contain_text("Enter asks Linus")
        box.evaluate("""input => {
          for (let i=0;i<2;i++)
            input.dispatchEvent(new KeyboardEvent("keydown",{key:"Enter",bubbles:true}))
        }""")
        expect(self.dialog).to_have_count(0)
        expect(self.p.locator(".conversation .response")).to_contain_text("completed today")
        expect(self.p.locator(".composer textarea")).to_have_value("Private scratch work")
        self.assertEqual([j["prompt"] for j in self.entries("job")], ["/today"])

    def test_invite_command_appears_and_disappears_with_role(self):
        self.seed()
        member = self.launch(OTHER)
        self.server.act(self.wid, "people.invite", address=OTHER)
        member.post(f"invitations/{self.wid}", accept=True)
        member.act(self.wid, "settings", group="personal", values={"setup": True})
        self.p.goto(member.url)
        expect(self.p.locator(".conversation")).to_be_visible()
        box = self.palette("Invite people")
        action = self.dialog.get_by_role("button", name="Invite people", exact=True)
        expect(action).to_have_count(0)
        self.server.act(self.wid, "people.role", address=OTHER, role="admin")
        expect(action).to_be_visible()
        action.focus()
        self.server.act(self.wid, "people.role", address=OTHER, role="member")
        expect(action).to_have_count(0)
        expect(box).to_be_focused()
