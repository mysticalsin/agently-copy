from playwright.sync_api import expect

from tests.base import OTHER, rev
from tests.ui_base import BrowserCase


class RosterOrder(BrowserCase):
    def setUp(self):
        super().setUp()
        self.seed()
        self.first = self.hire("Editor")
        self.second = self.hire("Planner")

    def hire(self, name):
        return self.server.act(self.wid, "agent.hire", name=name, purpose="Plan a team trip.")

    def choose_agent(self, name):
        return self.dialog.get_by_role("checkbox", name=name + " Agent")

    def create(self):
        expect(self.p.locator(".roster")).to_contain_text("Planner")
        self.click("New room")
        self.fill("name", "Trail meeting")
        self.choose_agent("Linus").uncheck()
        self.choose_agent("Planner").check()
        self.choose_agent("Editor").check()
        self.submit()
        expect(self.dialog).to_have_count(0)
        expect(self.p.locator(".heading-agent")).to_have_text("Trail meeting")

    def test_first_ticked_lead_updates_when_removed_and_maximum_is_keyboard_reversible(self):
        for i in range(10):
            self.hire("Helper " + str(i))
        expect(self.p.locator(".roster")).to_contain_text("Helper 9")
        self.create()
        room = self.entries("room")[0]
        self.assertEqual(room["lead"], self.second["id"])
        self.assertEqual(room["agents"], [self.second["id"], self.first["id"]])
        self.click("Members")
        self.click("Members and settings")
        lead = self.dialog.get_by_role("combobox", name="Lead", exact=True)
        expect(lead).to_have_value(self.second["id"])
        self.choose_agent("Planner").uncheck()
        expect(lead).to_have_value(self.first["id"])
        self.choose_agent("Planner").check()
        for i in range(10):
            self.choose_agent("Helper " + str(i)).press("Space")
        expect(self.choose_agent("Linus")).to_be_disabled()
        expect(self.dialog.get_by_role("status")).to_contain_text("12 agents")
        self.choose_agent("Helper 7").press("Space")
        expect(self.choose_agent("Linus")).to_be_enabled()
        self.submit()
        expect(self.dialog).to_have_count(0)
        self.assertEqual(self.entries("room")[0]["lead"], self.first["id"])

    def test_take_out_and_explicit_share_rollback_then_return_to_private(self):
        other = self.launch(OTHER)
        self.server.act(self.wid, "people.invite", address=OTHER)
        other.post(f"invitations/{self.wid}", accept=True)
        self.create()
        self.click("Members")
        self.click("Members and settings")
        self.dialog.locator(f"input[value='{OTHER}']").check()
        save = self.dialog.get_by_role("button", name="Save", exact=True)
        expect(save).to_be_disabled()
        self.click("Take out Editor", self.dialog)
        planner = self.dialog.locator(".room-review").filter(has_text="Planner")
        planner.locator("summary").press("Enter")
        planner.get_by_role("checkbox").press("Space")
        expect(save).to_be_enabled()
        self.server.act(self.wid, "agent.change", **rev(self.second), changes={"rules": "Read the latest plan."})
        save.click()
        expect(self.dialog.locator('[role="alert"]')).to_be_visible()
        self.assertFalse(self.entries("room")[0]["shared"])
        self.p.keyboard.press("Escape")
        self.click("Members")
        self.click("Members and settings")
        self.dialog.locator(f"input[value='{OTHER}']").check()
        self.click("Take out Editor", self.dialog)
        planner.locator("summary").click()
        expect(planner).to_contain_text("Read the latest plan.")
        planner.get_by_role("checkbox").check()
        self.submit()
        expect(self.dialog).to_have_count(0)
        def entries():
            return other.get("w/" + self.wid)["entries"]

        self.assertTrue(any(item["kind"] == "room" for item in entries()))
        self.assertFalse(any(item["id"] == self.first["id"] for item in entries()))
        self.click("Members")
        self.click("Members and settings")
        self.dialog.get_by_role("checkbox", name="People in the workspace you add").uncheck()
        expect(self.dialog.locator(f"input[value='{OTHER}']")).not_to_be_checked()
        self.submit()
        expect(self.dialog).to_have_count(0)
        self.assertFalse(any(item["kind"] == "room" for item in entries()))
