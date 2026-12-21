from playwright.sync_api import expect

from tests.base import OTHER
from tests.ui_base import BrowserCase


class RoomUI(BrowserCase):
    def setUp(self):
        super().setUp()
        self.seed()
        self.agents = []
        for name in ("Host", "Doer", "Reader"):
            agent = self.server.act(self.wid, "agent.hire", name=name, scope="workspace",
                                    purpose="Check room notes")
            self.agents.append(agent["id"])
        self.server.act(self.wid, "room.save", name="Journal", agents=self.agents,
                        rules="Use quotes.", goal="Cover local trails", location="Local")
        self.p.locator(".roster-row").filter(has_text="Journal").click()
        expect(self.p.locator(".heading-agent")).to_have_text("Journal")

    def test_versioned_workflow_canvas_review_and_receipts(self):
        p = self.p
        self.server.act(self.wid, "brain.add", scope="workspace", text="Ridge opens Thursday.")
        self.click("Workflows")
        self.click("Set up")
        self.dialog.locator("select[name=reviewer]").select_option(self.agents[2])
        self.dialog.locator("select[name=delivery]").select_option("Review a page")
        self.submit()
        expect(self.dialog).to_contain_text("Yes, start")
        p.keyboard.press("Escape")
        self.click("Canvas")
        p.locator(".ticket").filter(has_text="Department").click()
        self.click("Yes, start")
        self.click("Prepare request")
        self.fill("topic", "Ridge opening")
        self.submit()
        expect(p.locator(".composer textarea")).to_have_value("/work Ridge opening")
        p.locator(".composer textarea").press("Enter")
        expect(p.locator(".request")).to_contain_text("Ridge opens Thursday.")
        expect(p.locator(".work-cards .menu-item")).to_have_count(2)
        p.locator(".work-cards .menu-item").last.click()
        expect(self.dialog).to_contain_text("Verbatim check")
        p.keyboard.press("Escape")
        self.click("Save page")
        expect(p.locator(".turn .response")).to_contain_text("Saved")
        self.assertEqual(len(self.entries("artifact")), 1)
        self.click("Workflows")
        self.click("Edit", self.dialog)
        self.fill("name", "Editorial checks")
        self.submit()
        expect(self.dialog).to_contain_text("Department → Editorial checks")
        self.click("Yes, change")
        expect(self.dialog.locator(".revision")).to_have_count(2)
        old = self.dialog.locator(".revision").filter(has_text="v1 · Start")
        old.locator("summary").press("Enter")
        self.click("Bring back", old)
        self.click("Yes, bring back v1")
        self.click("Pause all work")
        expect(self.dialog).to_contain_text("Paused")
        p.reload()
        self.click("Workflows")
        self.click("Start again")
        self.click("Yes, resume")
        expect(self.dialog.locator(".revision")).to_have_count(4)
        self.assertEqual(self.entries("workflow")[0]["number"], 4)
        self.assertFalse(self.entries("workflow")[0]["paused"])

    def test_member_allowed_to_run_then_declines_and_leaves_feedback(self):
        p = self.p
        member = self.launch(OTHER)
        self.server.act(self.wid, "people.invite", address=OTHER)
        member.post(f"invitations/{self.wid}", accept=True)
        member.act(self.wid, "settings", group="personal", values={"dock": False, "setup": True})
        expect(p.locator(".roster-row")).to_have_count(4)
        room = self.entries("room")[0]
        self.server.act(self.wid, "room.save", id=room["id"], version=room["version"], agents=self.agents,
                        name="Journal", goal="Cover local trails", rules="Use quotes.", location="Local",
                        members=[OTHER])
        other = self.new_tab()
        other.goto(member.url)
        other.locator(".roster-row").filter(has_text="Journal").click()
        field = other.locator(".composer textarea")
        field.fill("/page Memo | Make a plan")
        field.press("Enter")
        expect(other.locator(".request")).to_contain_text("Waiting for the room owner")
        expect(p).to_have_title("(1) Studio · Agently Local")
        expect(other).to_have_title("Studio · Agently Local")
        expect(other.locator(".statusbar")).not_to_contain_text("need you")
        self.click("Run once")
        expect(p.locator(".request")).to_contain_text("Waiting for " + OTHER)
        expect(p).to_have_title("Studio · Agently Local")
        expect(other).to_have_title("(1) Studio · Agently Local")
        expect(p.locator(".statusbar")).not_to_contain_text("need you")
        self.click("No", other.locator(".request"))
        expect(other).to_have_title("Studio · Agently Local")
        self.click("Tell the room why", other)
        other.locator("dialog textarea").fill("Use a direct quote in each note.")
        self.click("Save to room memory", other)
        expect(p.locator(".turn")).to_contain_text("Room feedback")
        self.click("Status")
        expect(self.dialog).to_contain_text("0 of 1 decisions")
        expect(self.dialog).to_contain_text("Use a direct quote")
        p.keyboard.press("Escape")
        self.click("Memory")
        expect(p.locator(".panel")).to_contain_text("Use quotes.")
        expect(p.locator(".panel")).to_contain_text("Use a direct quote")
        self.assertFalse(self.entries("artifact"))
